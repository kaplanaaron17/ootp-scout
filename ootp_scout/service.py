"""What the application does, without deciding how to say it.

The command line and the window both need the same four operations: import an
export, rank what is stored, look a player up, weigh a trade. Each returns
structured results, so the window can put them in a sortable table and the
terminal can print them, without either re-implementing the other or scraping
the other's output.
"""

from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass, field

from . import (database, development, fielding, flagging, pitching,
               projection, standings, statline, tables, views)

# Below this many players there is nothing to fit a baseline against.
MIN_PLAYERS = 5

# How recently a player must have been seen to count as still being there.
# Keyed by what the window shows; the value is how many days back, with None
# meaning "no cutoff" and 0 meaning "only the most recent import".
SEEN_WINDOWS: dict[str, int | None] = {
    "any time": None,
    "newest import": 0,
    "last 30 days": 30,
    "last 90 days": 90,
    "last year": 365,
}
# Rating scales, and what an implied grade may not exceed on each.
SCALE_BOUNDS = {"20 to 80": (20.0, 80.0), "1 to 100": (1.0, 100.0),
                "1 to 20": (1.0, 20.0), "1 to 10": (1.0, 10.0),
                "2 to 8": (2.0, 8.0), "1 to 5": (1.0, 5.0)}


# Where a player's development factors sit in his stored ratings.
TRAIT_PREFIX = "trait "


class ScoutError(RuntimeError):
    """Something the user needs to fix, phrased for them rather than for a log."""


@dataclass
class ImportResult:
    league: str
    tag: str
    scale: str
    view_name: str
    players: int
    added: int
    updated: int
    skipped: list[tuple[str, str]] = field(default_factory=list)
    # Earlier observations dropped because this import replaced them.
    removed: int = 0
    # Older OOTP report files deleted from beside this one, and their size.
    pruned_files: int = 0
    pruned_bytes: int = 0
    role: str = ""


@dataclass
class ProjectionTable:
    """Everyone's projected season, split the way it is read."""

    league: str
    mode: str
    hitters: list = field(default_factory=list)
    pitchers: list = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass
class RankingResult:
    league: str
    mode: str
    grade_label: str
    fits: list = field(default_factory=list)
    findings: list = field(default_factory=list)
    fitted_on: int = 0
    shown: int = 0
    notes: list[str] = field(default_factory=list)


def _bounds(scale: str | None):
    return SCALE_BOUNDS.get((scale or "").strip())


def import_export(path: str, *, league: str | None = None, tag: str = "",
                  mode: str | None = None, replace: bool = False,
                  prune_reports: bool = False, db: str | None = None
                  ) -> ImportResult:
    """Read an OOTP export, project every player, and record them.

    `replace` overwrites: once the new rows are in, every earlier observation
    of the same league, ratings view and role is deleted and the file is
    compacted, so the store holds this list and nothing older.
    `prune_reports` deletes the older report files OOTP left beside this one.
    """
    if not os.path.exists(path):
        raise ScoutError(f"No such file: {path}")
    try:
        headers, raw = tables.read_table(path)
        if (not views.candidate_views(headers)
                and fielding.is_fielding_export(headers)):
            return import_fielding(path, headers, raw, league=league,
                                   prune_reports=prune_reports, db=db)
        view = views.identify_view(headers, mode=mode)
        rows, problems = views.parse_rows(headers, raw, view)
    except (OSError, ValueError) as error:
        raise ScoutError(str(error)) from error

    scale, reason = views.infer_scale(rows, view)
    if scale is None:
        raise ScoutError(f"Could not work out the rating scale - {reason}.")

    projected, trouble = projection.project_rows(rows, view, scale)
    if len(projected) < MIN_PLAYERS:
        raise ScoutError(
            f"Only {len(projected)} of {len(rows)} players could be projected. "
            + (trouble[0][1] if trouble else "Check the export."))

    by_name = {p.name.strip().lower(): p for p in projected}
    rwar = _runs_allowed_war(projected)

    from . import reports as report_finder
    resolved_league = (league or report_finder.league_from_path(path)
                       or "default")

    # Position ratings: from this export when it carries them, otherwise
    # carried over from the last time they were seen. A Fielding Ratings
    # export is a separate report, and overwriting the batters must not
    # quietly throw away what it contributed.
    is_batter = view.role == views.BATTER
    position_columns = fielding.find_columns(headers) if is_batter else {}
    earlier: dict[str, tuple[dict, str]] = {}
    if is_batter:
        connection = database.connect(db)
        try:
            for previous in database.latest(connection, mode=view.mode,
                                            role=views.BATTER,
                                            league=resolved_league):
                held = fielding.stored_ratings(database.to_projected(previous))
                if held:
                    earlier[previous["name_key"]] = (held,
                                                     previous["scale"] or scale)
        finally:
            connection.close()

    observations = []
    for row in rows:
        found = by_name.get(row.name.strip().lower())
        if found is None or row.grade is None:
            continue
        stored = statline.stored_line(found, view.role == views.PITCHER)
        if is_batter and stored:
            ratings = fielding.read_ratings(row.values, position_columns)
            rating_scale = scale
            if not ratings and row.name.strip().lower() in earlier:
                ratings, rating_scale = earlier[row.name.strip().lower()]
            stored.update(fielding.position_fields(stored, ratings,
                                                   rating_scale))
        age = row.age
        ratings = {c: row.values.get(c, "") for c in view.rating_columns}
        # Personality and injury, when the view carries them. Stored beside
        # the ratings under lower-case keys, which sort after the ratings.
        for trait, level in development.read_traits(row.values).items():
            ratings[TRAIT_PREFIX + trait] = level
        observations.append(database.Observation(
            name=row.name, mode=view.mode, role=view.role,
            league=resolved_league, tag=tag or "",
            team=row.team, position=row.position,
            age=int(age) if age.isdigit() else None,
            grade=row.grade, war=found.war,
            rwar=rwar.get(row.name.strip().lower()),
            scouting_accuracy=row.scouting_accuracy, scale=scale,
            ratings=ratings, projected=stored))

    connection = database.connect(db)
    removed = 0
    try:
        added, updated = database.record(connection, observations,
                                         source=os.path.basename(path))
        if replace:
            # Only after the new rows are safely in. Deleting first would
            # leave nothing at all behind if the import then failed.
            stamp = database.newest_stamp(connection, resolved_league,
                                          view.mode, view.role) or ""
            removed = database.forget_older_than(
                connection, resolved_league, view.mode, view.role, stamp)
            if removed:
                database.compact(connection)
    finally:
        connection.close()

    pruned = report_finder.prune_older(path) if prune_reports else None

    return ImportResult(league=resolved_league, tag=tag, scale=scale,
                        view_name=view.ootp_view_name, players=len(observations),
                        added=added, updated=updated, removed=removed,
                        pruned_files=pruned.files if pruned else 0,
                        pruned_bytes=pruned.bytes if pruned else 0,
                        role=view.role,
                        skipped=trouble + [(f"line {n}", d) for n, d in problems])


def import_fielding(path: str, headers: list[str], raw: list[list[str]], *,
                    league: str | None = None, prune_reports: bool = False,
                    db: str | None = None) -> ImportResult:
    """Add a Fielding Ratings export's position ratings to stored hitters.

    It carries no hitting ratings, so it projects nothing on its own: each
    player is matched by name to his latest stored batting line in the
    league, and his fielding at every position is worked out from that.
    Import the batting view first.
    """
    from . import reports as report_finder
    resolved_league = (league or report_finder.league_from_path(path)
                       or "default")
    columns = fielding.find_columns(headers)
    cleaned = [h.replace("▾", "").replace("▴", "").strip() for h in headers]

    connection = database.connect(db)
    matched = 0
    skipped: list[tuple[str, str]] = []
    try:
        stored_rows: dict[str, list] = {}
        for row in database.latest(connection, role=views.BATTER,
                                   league=resolved_league):
            stored_rows.setdefault(row["name_key"], []).append(row)
        if not stored_rows:
            raise ScoutError(
                f"No hitters stored for {resolved_league} yet. Import the "
                "Batting Ratings view first, then the Fielding Ratings one.")
        for cells in raw:
            values = dict(zip(cleaned, cells))
            name = (values.get("Name") or "").strip()
            if not name:
                continue
            ratings = fielding.read_ratings(values, columns)
            held = stored_rows.get(name.lower())
            if not held:
                if (values.get("POS") or "").strip().upper() not in {
                        "SP", "RP", "CL", "P"}:
                    skipped.append((name, "no batting line stored"))
                continue
            for row in held:
                projected = database.to_projected(row)
                for key in [k for k in projected
                            if k.split("_", 1)[0] in ("rating", "fld", "def",
                                                      "war")
                            and k.split("_", 1)[-1] in fielding.POSITIONS]:
                    del projected[key]
                projected.update(fielding.position_fields(
                    projected, ratings, row["scale"] or "20 to 80"))
                database.set_projected(connection, row["id"], projected)
            matched += 1
        connection.commit()
    finally:
        connection.close()

    if not matched:
        raise ScoutError("None of the players in this fielding report match "
                         f"a hitter stored for {resolved_league}.")
    pruned = report_finder.prune_older(path) if prune_reports else None
    return ImportResult(league=resolved_league, tag="", scale="",
                        view_name="Fielding Ratings", players=matched,
                        added=0, updated=matched,
                        pruned_files=pruned.files if pruned else 0,
                        pruned_bytes=pruned.bytes if pruned else 0,
                        role=views.BATTER, skipped=skipped)


def _runs_allowed_war(projected) -> dict[str, float]:
    """rWAR for whichever of these carried innings."""
    arms = [p for p in projected if p.innings and p.innings > 0]
    if not arms:
        return {}
    total_ip = sum(p.innings for p in arms)
    total_runs = sum(p.runs for p in arms)
    total_war = sum(p.war for p in arms)
    baseline = ((pitching.RUNS_PER_WIN * total_war + total_runs) * 9.0
                / total_ip)
    return {p.name.strip().lower():
            (baseline - 9.0 * p.runs / p.innings) / pitching.RUNS_PER_WIN
            * p.innings / 9.0
            for p in arms}


def leagues(db: str | None = None) -> list[dict]:
    connection = database.connect(db)
    try:
        return database.leagues(connection)
    finally:
        connection.close()


def tags(league: str | None = None, db: str | None = None):
    connection = database.connect(db)
    try:
        return database.tags(connection, league)
    finally:
        connection.close()


def teams(league: str | None = None, db: str | None = None):
    connection = database.connect(db)
    try:
        return database.teams(connection, league)
    finally:
        connection.close()


def seen_cutoff(connection, league: str | None, seen: str | None) -> str | None:
    """Turn a window label into the date a player must have been seen on."""
    if not seen or seen not in SEEN_WINDOWS:
        return None
    days = SEEN_WINDOWS[seen]
    if days is None:
        return None
    if days == 0:
        return database.newest_day(connection, league)
    cutoff = dt.date.today() - dt.timedelta(days=days)
    return cutoff.isoformat()


def _subjects(rows) -> list[flagging.Subject]:
    """Database rows as the things the analysis works on."""
    return [
        flagging.Subject(
            name=r["name"], position=r["position"] or "", grade=r["grade"],
            war=r["war"], is_pitcher=r["role"] == views.PITCHER,
            rwar=r["rwar"],
            meta={"scouting_accuracy": r["scouting_accuracy"] or "",
                  "age": str(r["age"]) if r["age"] is not None else "",
                  "team": r["team"] or "",
                  "seen": (r["seen_at"] or "")[:10]},
            ratings=database.to_ratings(r),
            projected=database.to_projected(r))
        for r in rows if r["grade"] is not None and r["war"] is not None]


def project_standings(*, league: str | None = None, games: int = 162,
                      seen: str | None = "newest import",
                      db: str | None = None) -> standings.Standings:
    """Every team's best roster, totalled into a projected record.

    `seen` defaults to the newest import rather than to everything, because a
    roster is a snapshot: a player traded in March is on one team's roster and
    not the other's, and showing him on both would double-count him.
    """
    connection = database.connect(db)
    try:
        held = database.leagues(connection)
        if not held:
            raise ScoutError("Nothing recorded yet - import an export first.")
        if league is None:
            if len(held) > 1:
                names = ", ".join(repr(e["league"]) for e in held)
                raise ScoutError(
                    "This database holds several leagues, which are never "
                    f"combined. Choose one: {names}")
            league = held[0]["league"]

        since = seen_cutoff(connection, league, seen)
        rows = database.latest(connection, mode=views.CURRENT, league=league,
                               seen_since=since)
    finally:
        connection.close()

    if not rows:
        raise ScoutError(f"Nothing recorded for {league}.")

    table = standings.project_standings(_subjects(rows), league=league,
                                        games=games)
    if not table.teams:
        raise ScoutError(table.notes[0] if table.notes
                         else f"No rosters could be built for {league}.")
    if since:
        table.notes.insert(0, f"Rosters as of {since}.")
    return table


def _choose_league(connection, league: str | None) -> str:
    held = database.leagues(connection)
    if not held:
        raise ScoutError("Nothing recorded yet - import an export first.")
    if league is None:
        if len(held) > 1:
            names = ", ".join(repr(e["league"]) for e in held)
            raise ScoutError(
                "This database holds several leagues, which are never "
                f"combined. Choose one: {names}")
        league = held[0]["league"]
    return league


def projections(*, league: str | None = None, mode: str | None = None,
                team: str | None = None, seen: str | None = None,
                db: str | None = None) -> ProjectionTable:
    """Every stored player's projected season, hitters and pitchers apart.

    No fit and no baseline: this is the projection itself, so it works for a
    pool of three as well as three hundred. Each list comes back best first by
    WAR. Which list a player lands in follows the view he was imported from,
    because that is what decided which model projected him.
    """
    connection = database.connect(db)
    notes: list[str] = []
    try:
        league = _choose_league(connection, league)
        if mode is None:
            counts: dict[str, int] = {}
            for row in database.latest(connection, league=league):
                counts[row["mode"]] = counts.get(row["mode"], 0) + 1
            mode = max(counts, key=counts.get) if counts else views.CURRENT
        since = seen_cutoff(connection, league, seen)
        rows = database.latest(connection, mode=mode, league=league,
                               team=team, seen_since=since)
    finally:
        connection.close()

    subjects = _subjects(rows)
    missing = sum(1 for s in subjects if not s.projected)
    if missing:
        notes.append(f"{missing} player(s) were recorded by an older version "
                     "without a projected season - import them again to "
                     "see one.")
    best = sorted(subjects, key=lambda s: s.war, reverse=True)
    return ProjectionTable(
        league=league, mode=mode,
        hitters=[s for s in best if not s.is_pitcher],
        pitchers=[s for s in best if s.is_pitcher], notes=notes)


def rank(*, league: str | None = None, mode: str | None = None,
         role: str | None = None, team: str | None = None,
         tag: str | None = None, fit_on_tag: bool = False,
         fit_on_team: bool = False,
         min_grade: float | None = None, degree: int = 1,
         shape: str = "monotone", position_adjust: bool = True,
         split_starters: bool = True, pool_roles: bool = False,
         seen: str | None = None, db: str | None = None) -> RankingResult:
    """Fit everything stored and rank it. The window's main view."""
    connection = database.connect(db)
    notes: list[str] = []
    try:
        held = database.leagues(connection)
        if not held:
            raise ScoutError("Nothing recorded yet - import an export first.")
        if league is None:
            if len(held) > 1:
                names = ", ".join(repr(e["league"]) for e in held)
                raise ScoutError(
                    "This database holds several leagues, which are never "
                    f"combined. Choose one: {names}")
            league = held[0]["league"]

        if mode is None:
            counts: dict[str, int] = {}
            for row in database.latest(connection, league=league):
                counts[row["mode"]] = counts.get(row["mode"], 0) + 1
            if not counts:
                raise ScoutError(f"Nothing recorded for {league}.")
            mode = max(counts, key=counts.get)

        tagged = set()
        if tag:
            tagged = {r["name_key"] for r in
                      database.latest(connection, mode=mode, league=league,
                                      tag=tag)}
            if not tagged:
                raise ScoutError(f"No players tagged {tag!r} in {league}.")

        on_team = set()
        if team and not fit_on_team:
            # Who to show. The fit still spans the league, because "underrated"
            # has to mean underrated against the league - measuring a player
            # against his own teammates answers a different question, and a
            # 24-man club is too few to fit anything on anyway.
            on_team = {r["name_key"] for r in
                       database.latest(connection, mode=mode, league=league,
                                       team=team)}
            if not on_team:
                raise ScoutError(f"No players on a team matching {team!r} "
                                 f"in {league}.")

        since = seen_cutoff(connection, league, seen)
        rows = database.latest(connection, mode=mode, role=role,
                               team=team if fit_on_team else None,
                               league=league, tag=tag if fit_on_tag else None,
                               seen_since=since)
        if since:
            everyone = database.latest(connection, mode=mode, role=role,
                                       team=team if fit_on_team else None,
                                       league=league,
                                       tag=tag if fit_on_tag else None)
            dropped = len(everyone) - len(rows)
            if dropped:
                notes.append(f"Hid {dropped} player(s) not seen since {since} "
                             "- traded, released or retired.")
        else:
            newest = database.newest_day(connection, league)
            stale = sum(1 for r in rows if (r["seen_at"] or "")[:10] < newest)                 if newest else 0
            if stale:
                notes.append(f"{stale} player(s) were last seen before "
                             f"{newest} and may have left. Set Seen to "
                             "'newest import' to hide them.")
        scales = {r["scale"] for r in rows if r["scale"]}
    finally:
        connection.close()

    subjects = _subjects(rows)

    if role:
        pitching_positions = {"SP", "RP", "CL", "P", "MR", "SR"}
        wanted = role == views.PITCHER
        before = len(subjects)
        subjects = [s for s in subjects
                    if (flagging.normalize_position(s.position)
                        in pitching_positions) == wanted]
        if before != len(subjects):
            notes.append(f"Ignored {before - len(subjects)} player(s) whose "
                         "position belongs to the other role.")

    if min_grade is not None:
        before = len(subjects)
        subjects = [s for s in subjects if s.grade >= min_grade]
        if before != len(subjects):
            notes.append(f"Ignored {before - len(subjects)} player(s) graded "
                         f"below {min_grade:.0f}.")
    else:
        below = sum(1 for s in subjects if s.war < 0)
        if subjects and below / len(subjects) > 0.35:
            notes.append(
                f"{below / len(subjects):.0%} of these project below "
                "replacement. They never take the field but they set the "
                "baseline, which flattens everyone above them. Consider a "
                "grade floor.")

    if len(subjects) < MIN_PLAYERS:
        what = f"{role}s" if role else "players"
        where = f" seen since {since}" if since else ""
        raise ScoutError(
            f"Only {len(subjects)} {what} left to fit against{where}. "
            + ("The newest import may not have covered that role - each "
               "ratings view is exported separately." if role else
               "Widen the filters, or import a larger pool."))

    analysis = flagging.analyze(
        subjects, degree=degree, split_by_role=not pool_roles,
        position_adjust=position_adjust, shape=shape,
        split_starters=split_starters,
        grade_bounds=_bounds(next(iter(scales)) if len(scales) == 1 else None))

    findings = analysis.findings
    if tag and not fit_on_tag:
        findings = [f for f in findings
                    if f.subject.name.strip().lower() in tagged]
        notes.append(f"Showing {len(findings)} tagged {tag!r}, measured "
                     f"against all {len(subjects)}.")
    if team and not fit_on_team:
        findings = [f for f in findings
                    if f.subject.name.strip().lower() in on_team]
        notes.append(f"Showing {len(findings)} on {team}, measured against "
                     f"all {len(subjects)} in the league.")

    return RankingResult(
        league=league, mode=mode,
        grade_label="POT" if mode == views.POTENTIAL else "OVR",
        fits=analysis.fits, findings=findings, fitted_on=len(subjects),
        shown=len(findings), notes=notes)


def history(name: str, league: str | None = None, db: str | None = None):
    """One player's observations, oldest first, plus near-matches."""
    connection = database.connect(db)
    try:
        matches = database.search(connection, name)
        if not matches:
            return [], []
        exact = [m for m in matches
                 if m["name"].strip().lower() == name.strip().lower()]
        chosen = exact[0]["name"] if exact else matches[0]["name"]
        return database.history(connection, chosen, league=league), matches
    finally:
        connection.close()


def compare(side_a: list[str], side_b: list[str], **kwargs) -> dict:
    """Weigh two packages against one ranking."""
    ranking = rank(**kwargs)
    by_name = {f.subject.name.strip().lower(): f for f in ranking.findings}

    def resolve(names):
        found, missing = [], []
        for raw in names:
            key = raw.strip().lower()
            if not key:
                continue
            if key in by_name:
                found.append(by_name[key])
                continue
            partial = [f for k, f in by_name.items() if key in k]
            if len(partial) == 1:
                found.append(partial[0])
            else:
                missing.append(raw)
        return found, missing

    a, missing_a = resolve(side_a)
    b, missing_b = resolve(side_b)
    if missing_a or missing_b:
        raise ScoutError("No single player matches: "
                         + ", ".join(missing_a + missing_b))
    if not a and not b:
        raise ScoutError("Name at least one player on one side.")

    return {
        "ranking": ranking,
        "a": a, "b": b,
        "a_war": sum(f.subject.war for f in a),
        "b_war": sum(f.subject.war for f in b),
        "a_gap": sum(f.residual for f in a),
        "b_gap": sum(f.residual for f in b),
    }


@dataclass
class DevelopmentRow:
    """One player, current against potential, and what the model expects."""

    name: str
    team: str
    position: str
    role: str
    age: int | None
    scale: str
    scouting: str
    traits: dict[str, str]
    outlook: development.Outlook

    @property
    def is_pitcher(self) -> bool:
        return self.role == views.PITCHER


@dataclass
class DevelopmentTable:
    league: str
    rows: list[DevelopmentRow] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def traits_of(ratings: dict[str, str]) -> dict[str, str]:
    return {k[len(TRAIT_PREFIX):]: v for k, v in ratings.items()
            if k.startswith(TRAIT_PREFIX) and v}


def development_outlooks(*, league: str | None = None, team: str | None = None,
                         seen: str | None = None, speed: float = 1.0,
                         target: str = "default", db: str | None = None
                         ) -> DevelopmentTable:
    """Every player held on both current and potential ratings, with the
    chance he reaches his potential.

    Needs both imports: the current view gives where he is, the potential
    view where the scout thinks he can get. A player in only one of them is
    left out, and counted in the notes.
    """
    connection = database.connect(db)
    try:
        league = _choose_league(connection, league)
        since = seen_cutoff(connection, league, seen)
        now = {r["name_key"]: r for r in database.latest(
            connection, mode=views.CURRENT, league=league, team=team,
            seen_since=since)}
        ceiling = {r["name_key"]: r for r in database.latest(
            connection, mode=views.POTENTIAL, league=league, team=team,
            seen_since=since)}
    finally:
        connection.close()

    rows: list[DevelopmentRow] = []
    for key, current in now.items():
        potential = ceiling.get(key)
        if potential is None or potential["role"] != current["role"]:
            continue
        current_ratings = database.to_ratings(current)
        potential_ratings = database.to_ratings(potential)
        traits = {**traits_of(potential_ratings), **traits_of(current_ratings)}
        age = current["age"] if current["age"] is not None else potential["age"]
        scale = current["scale"] or potential["scale"] or "20 to 80"
        scouting = (current["scouting_accuracy"]
                    or potential["scouting_accuracy"] or "")
        view = development.outlook(
            # A whole-year age is somewhere inside that year; take the middle.
            (age + 0.5) if age is not None else 27.0,
            current=current["grade"], potential=potential["grade"],
            tools=development.tools_from(current["role"], current_ratings,
                                         potential_ratings),
            scale=scale, traits=traits, scouting=scouting,
            speed=speed, target=target)
        rows.append(DevelopmentRow(
            name=current["name"], team=current["team"] or "",
            position=current["position"] or "", role=current["role"],
            age=age, scale=scale, scouting=scouting, traits=traits,
            outlook=view))

    notes = []
    only = len(set(now) ^ set(ceiling))
    if not now or not ceiling:
        missing = "current" if not now else "potential"
        notes.append(f"No {missing} ratings imported for this league. Import "
                     "both the ratings view and its (Potential) view to see "
                     "who will reach his potential.")
    elif only:
        notes.append(f"{only} player(s) appear in only one of the current and "
                     "potential imports and are left out.")
    rows.sort(key=lambda r: (r.outlook.chance is None,
                             -(r.outlook.chance or 0.0)))
    return DevelopmentTable(league=league, rows=rows, notes=notes)
