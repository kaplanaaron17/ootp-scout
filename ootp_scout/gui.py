"""The desktop window.

Nothing is decided here. Every button calls `service`, which the command line
also calls, so the two cannot disagree about what a number means. This module
is only responsible for asking, showing and complaining.

tkinter is used because it ships with Python: a person who downloads a built
application should not need anything, and a person running from source should
not need a package manager either.
"""

from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
import traceback
from tkinter import filedialog, messagebox, ttk

from . import development, fielding, reports, service, spreadsheet, statline

TITLE = "OOTP Scout"

# The analysis, which every row carries whatever the player does.
COLUMNS = [
    ("rank", "#", 45),
    ("name", "Player", 165),
    ("team", "Team", 120),
    ("position", "Pos", 45),
    ("age", "Age", 45),
    ("grade", "Grade", 55),
    ("implied", "Implied", 65),
    ("gap", "+/-", 50),
    ("war", "WAR", 60),
    ("expected", "Expected", 70),
    ("diff", "Diff", 60),
    ("z", "z", 50),
    ("scouting", "Scouting", 90),
    ("seen", "Seen", 85),
]

# Projected stats, as (stat key, heading, width, decimals). Which block is
# shown follows the Role filter, because the two roles share almost no stats
# worth a column: ERA says nothing about a hitter and OPS+ nothing about an
# arm, and carrying both sets at once means half of every row is empty.
#
# OPS+ is the model's own wRC+. The calculator derives a hitter's runs above
# average straight from OPS+ (RUN_PA * (OPS+/100 - 1) * PA), and RUN_PA is
# league runs per plate appearance, so wRC+'s definition collapses to OPS+
# exactly. A second column under the other name would be the same number
# twice.
BATTING_STATS = [
    ("plate_appearances", "PA", 50, 0),
    ("home_runs", "HR", 45, 0),
    ("avg", "AVG", 52, 3),
    ("obp", "OBP", 52, 3),
    ("slg", "SLG", 52, 3),
    ("iso", "ISO", 52, 3),
    ("woba", "wOBA", 55, 3),
    ("wrc_plus", "wRC+", 52, 0),
    ("bb_rate", "BB%", 52, 1),
    ("k_rate", "K%", 52, 1),
]
PITCHING_STATS = [
    ("starts", "GS", 42, 0),
    ("innings", "IP", 52, 1),
    ("era", "ERA", 50, 2),
    ("fip", "FIP", 50, 2),
    ("whip", "WHIP", 52, 2),
    ("hr_9", "HR/9", 52, 1),
    ("k_rate", "K%", 52, 1),
    ("bb_rate", "BB%", 52, 1),
    ("war_200", "WAR/200", 62, 1),
]
# What a mixed pool shows: the few that read sensibly side by side, with the
# cells that do not apply left blank rather than zeroed.
MIXED_STATS = [
    ("plate_appearances", "PA", 50, 0),
    ("innings", "IP", 52, 1),
    ("wrc_plus", "wRC+", 52, 0),
    ("era", "ERA", 50, 2),
    ("war_200", "WAR/200", 62, 1),
]
RWAR_COLUMN = ("rwar", "rWAR", 55, 2)

# The Projections tabs: who the player is, then his projected season. No fit,
# no baseline - just what the model says he will do, best first by WAR.
PROJECTION_IDENTITY = [
    ("name", "Player", 165),
    ("team", "Team", 120),
    ("position", "Pos", 45),
    ("age", "Age", 45),
    ("grade", "Grade", 55),
]
# The projection measured against his overall rating, the same comparison the
# Underrated tab makes: the grade his WAR implies, the gap to the grade he
# has, the WAR his grade would predict, how far he projects above it, and
# how unusual that is. Rows are tinted the same way too.
COMPARISON = [
    ("implied", "Implied", 60, "{:.0f}"),
    ("gap", "+/-", 45, "{:+.0f}"),
    ("expected", "Exp WAR", 65, "{:.1f}"),
    ("diff", "Diff", 55, "{:+.1f}"),
    ("z", "z", 50, "{:+.2f}"),
]
# vL and vR are the same season projected from the split ratings, and WAR
# splits blends the two by how much of a season falls on each side - see
# projection.SHARE_VS_LHP.
# Bat, BsR, Fld and PosAdj are WAR's own terms in runs, so a hitter's WAR can
# be read as where it came from: Def is Fld plus PosAdj, FanGraphs style.
HITTER_PROJECTION = [
    ("plate_appearances", "PA", 50, 0),
    ("avg", "AVG", 52, 3),
    ("obp", "OBP", 52, 3),
    ("slg", "SLG", 52, 3),
    ("home_runs", "HR", 45, 0),
    ("stolen_bases", "SB", 45, 0),
    ("woba", "wOBA", 55, 3),
    ("wrc_plus", "wRC+", 52, 0),
    ("batting_runs", "Bat", 52, 1),
    ("baserunning_runs", "BsR", 52, 1),
    ("fielding_runs", "Fld", 52, 1),
    ("position_runs", "PosAdj", 60, 1),
    ("defense_runs", "Def", 52, 1),
    ("war", "WAR", 55, 1),
    ("wrc_plus_vl", "wRC+ vL", 68, 0),
    ("wrc_plus_vr", "wRC+ vR", 68, 0),
    ("war_split", "WAR splits", 80, 1),
    ("best_position", "Best pos", 65, 0),
    ("best_war", "WAR there", 72, 1),
]
PITCHER_PROJECTION = [
    ("games", "G", 42, 0),
    ("starts", "GS", 42, 0),
    ("innings", "IP", 55, 1),
    ("era", "ERA", 50, 2),
    ("fip", "FIP", 50, 2),
    ("whip", "WHIP", 52, 2),
    ("k_9", "K/9", 50, 1),
    ("bb_9", "BB/9", 50, 1),
    ("hr_9", "HR/9", 50, 1),
    ("k_rate", "K%", 52, 1),
    ("bb_rate", "BB%", 52, 1),
    ("war", "WAR", 55, 1),
    ("war_200", "WAR/200", 70, 1),
    ("era_vl", "ERA vL", 58, 2),
    ("era_vr", "ERA vR", 58, 2),
    ("war_split", "WAR splits", 80, 1),
]
PROJECTION_TABS = {"hitters": ("Hitting projections", HITTER_PROJECTION),
                   "pitchers": ("Pitching projections", PITCHER_PROJECTION)}

# The Development tab: current against potential, and the model's verdict.
DEVELOPMENT_COLUMNS = [
    ("name", "Player", 165),
    ("team", "Team", 120),
    ("position", "Pos", 45),
    ("age", "Age", 45),
    ("current", "OVR", 50),
    ("potential", "POT", 50),
    ("gap", "Gap", 50),
    ("peak", "Exp peak", 70),
    ("chance", "Chance", 65),
    ("closes", "Closes", 60),
    ("work_ethic", "WE", 60),
    ("intelligence", "INT", 60),
    ("injury", "Prone", 70),
    ("dev_risk", "Dev risk", 70),
    ("verdict", "Verdict", 330),
]
DEVELOPMENT_TINTS = {"likely": "#c7efce", "possible": "#fff2cc",
                     "unlikely": "#fce4d6"}

# Row tints, matching the spreadsheet so the two read alike.
TAGS = {
    "strong_up": "#c7efce",
    "notable_up": "#fff2cc",
    "notable_down": "#fce4d6",
    "strong_down": "#ffc7ce",
}


class ScoutWindow(tk.Tk):
    def __init__(self, db: str | None = None):
        super().__init__()
        self.db = db
        self.title(TITLE)
        self.geometry("1300x720")
        self.minsize(900, 500)

        self._results: list = []
        self._sort_column = None
        self._sort_reverse = False
        self._work: queue.Queue = queue.Queue()
        self._alive = True
        self._pump = None
        self._busy = 0

        self._projected: dict[str, list] = {"hitters": [], "pitchers": []}
        self._comparison: dict = {}
        self._projection_items: dict[str, dict] = {"hitters": {},
                                                   "pitchers": {}}
        self._projection_sort: dict[str, tuple] = {
            "hitters": ("war", True), "pitchers": ("war", True)}
        self._developing: list = []
        self._development_items: dict = {}
        self._development_sort: tuple = ("chance", True)

        self._build_toolbar()
        self._build_filters()
        # The status bar is packed before the tabs so that it keeps its place
        # at the bottom when the window is made small; the tabs take the rest.
        self._build_status()
        self._build_tabs()

        # Closing the window has to stop the pump. Otherwise the next tick
        # fires at widgets that are already gone, and Tcl complains about a
        # command name rather than anything a reader could act on.
        self.bind("<Destroy>", self._stopping)

        self._pump = self.after(100, self._drain)
        self.after(200, self.refresh_sources)

    def _stopping(self, event):
        if event.widget is not self:
            return
        self._alive = False
        if self._pump is not None:
            self.after_cancel(self._pump)
            self._pump = None

    # --- layout -------------------------------------------------------------

    def _build_toolbar(self):
        bar = ttk.Frame(self, padding=(10, 8))
        bar.pack(fill="x")

        ttk.Button(bar, text="Import newest OOTP report",
                   command=self.import_latest).pack(side="left")
        ttk.Button(bar, text="Import a file…",
                   command=self.import_file).pack(side="left", padx=(6, 0))
        ttk.Label(bar, text="Tag").pack(side="left", padx=(16, 4))
        self.tag_entry = ttk.Entry(bar, width=14)
        self.tag_entry.pack(side="left")

        # On by default: a new list replaces the last one rather than piling
        # up beside it. Untick to keep a history across imports.
        self.replace = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="Overwrite previous import",
                        variable=self.replace).pack(side="left", padx=(12, 0))
        self.prune = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="Delete old OOTP reports",
                        variable=self.prune).pack(side="left", padx=(8, 0))


    def _build_filters(self):
        top = ttk.Frame(self, padding=(10, 0, 10, 4))
        top.pack(fill="x")
        bottom = ttk.Frame(self, padding=(10, 0, 10, 8))
        bottom.pack(fill="x")

        def label(parent, text):
            ttk.Label(parent, text=text).pack(side="left", padx=(0, 4))

        label(top, "League")
        self.league = ttk.Combobox(top, width=20, state="readonly")
        self.league.pack(side="left", padx=(0, 12))
        self.league.bind("<<ComboboxSelected>>",
                         lambda _e: self.refresh_choices())

        label(top, "Team")
        self.team = ttk.Combobox(top, width=24, state="readonly")
        self.team.pack(side="left", padx=(0, 12))

        label(top, "Ratings")
        self.mode = ttk.Combobox(top, width=10, state="readonly",
                                 values=["current", "potential"])
        self.mode.set("current")
        self.mode.pack(side="left", padx=(0, 12))

        label(top, "Role")
        self.role = ttk.Combobox(top, width=9, state="readonly",
                                 values=["all", "batter", "pitcher"])
        self.role.set("all")
        self.role.pack(side="left")

        # The tools sit at the end of the second filter row, which has room for
        # them; the import row above is full with its two checkboxes.
        ttk.Button(bottom, text="Export to spreadsheet…",
                   command=self.export_spreadsheet).pack(side="right")
        ttk.Button(bottom, text="Trade…",
                   command=self.open_trade).pack(side="right", padx=(0, 6))
        ttk.Button(bottom, text="Player history…",
                   command=self.open_history).pack(side="right", padx=(0, 6))
        ttk.Button(bottom, text="Standings",
                   command=self.open_standings).pack(side="right", padx=(0, 6))

        label(bottom, "Group")
        self.tag = ttk.Combobox(bottom, width=20, state="readonly")
        self.tag.pack(side="left", padx=(0, 12))

        label(bottom, "Seen")
        self.seen = ttk.Combobox(bottom, width=14, state="readonly",
                                 values=list(service.SEEN_WINDOWS))
        self.seen.set("any time")
        self.seen.pack(side="left", padx=(0, 12))

        label(bottom, "Ignore below")
        self.floor = ttk.Spinbox(bottom, width=5, from_=0, to=100, increment=5)
        self.floor.set(0)
        self.floor.pack(side="left", padx=(0, 12))

        label(bottom, "Find")
        self.find = ttk.Entry(bottom, width=18)
        self.find.pack(side="left", padx=(0, 12))
        # Filtering by name only hides rows, so it needs no refit - redrawing
        # from the findings already in hand is instant.
        self.find.bind("<KeyRelease>", lambda _e: self._redraw_all())

        ttk.Button(bottom, text="Show", command=self.refresh_all).pack(
            side="left")

    def _build_tabs(self):
        """Projections first: they are what an import is usually for."""
        self.tabs = ttk.Notebook(self, padding=(10, 0))
        self.tabs.pack(fill="both", expand=True)
        self.projection_trees: dict[str, ttk.Treeview] = {}
        for kind, (title, _stats) in PROJECTION_TABS.items():
            frame = ttk.Frame(self.tabs)
            self.tabs.add(frame, text=title)
            self.projection_trees[kind] = self._projection_table(frame, kind)
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text="Underrated")
        self._build_table(frame)
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text="Development")
        self._build_development(frame)
        self.projection_note = tk.StringVar(value="")

    def _build_development(self, frame):
        """Who will reach his potential, and a by-hand check for anyone."""
        bar = ttk.Frame(frame, padding=(0, 6))
        bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Label(bar, text="League development speed").pack(side="left")
        self.dev_speed = ttk.Spinbox(bar, width=6, from_=0.1, to=3.0,
                                     increment=0.05, format="%.3f")
        self.dev_speed.set("1.000")
        self.dev_speed.pack(side="left", padx=(4, 12))
        ttk.Label(bar, text="Development ends").pack(side="left")
        self.dev_target = ttk.Combobox(bar, width=9, state="readonly",
                                       values=list(development.TARGETS))
        self.dev_target.set("default")
        self.dev_target.pack(side="left", padx=(4, 12))
        ttk.Button(bar, text="Apply",
                   command=self.refresh_development).pack(side="left")
        ttk.Button(bar, text="Check a player by hand…",
                   command=self.open_development_check).pack(side="right")
        self.development_note = tk.StringVar(value=(
            "Needs both a current and a potential ratings import."))
        ttk.Label(bar, textvariable=self.development_note).pack(
            side="left", padx=(12, 0))

        inner = ttk.Frame(frame)
        inner.grid(row=1, column=0, sticky="nsew")
        frame.rowconfigure(1, weight=1)
        frame.columnconfigure(0, weight=1)
        tree = ttk.Treeview(inner, show="headings", selectmode="browse",
                            columns=[c[0] for c in DEVELOPMENT_COLUMNS])
        for key, heading, width in DEVELOPMENT_COLUMNS:
            tree.heading(key, text=heading,
                         command=lambda k=key: self.sort_development(k))
            tree.column(key, width=width, stretch=key == "verdict",
                        anchor="w" if key in ("name", "team", "verdict")
                        else "center")
        for name, colour in DEVELOPMENT_TINTS.items():
            tree.tag_configure(name, background=colour)
        tree.bind("<Double-1>", lambda _e: self.open_development_card())
        tree.bind("<Return>", lambda _e: self.open_development_card())
        self._scrolled(inner, tree)
        self.development_tree = tree

    def _projection_table(self, frame, kind) -> ttk.Treeview:
        tree = ttk.Treeview(frame, show="headings", selectmode="browse")
        stats = PROJECTION_TABS[kind][1]
        keys = ([c[0] for c in PROJECTION_IDENTITY]
                + [c[0] for c in COMPARISON] + [s[0] for s in stats])
        tree.configure(columns=keys)
        for key, heading, width in PROJECTION_IDENTITY:
            tree.heading(key, text=heading,
                         command=lambda k=key, w=kind: self.sort_projections(w, k))
            tree.column(key, width=width, stretch=False,
                        anchor="w" if key in ("name", "team") else "center")
        for key, heading, width, _form in COMPARISON:
            tree.heading(key, text=heading,
                         command=lambda k=key, w=kind: self.sort_projections(w, k))
            tree.column(key, width=width, stretch=False, anchor="center")
        for name, colour in TAGS.items():
            tree.tag_configure(name, background=colour)
        for key, heading, width, _decimals in stats:
            tree.heading(key, text=heading,
                         command=lambda k=key, w=kind: self.sort_projections(w, k))
            tree.column(key, width=width, stretch=False, anchor="center")
        tree.bind("<Double-1>", lambda _e, w=kind: self.open_projection_card(w))
        tree.bind("<Return>", lambda _e, w=kind: self.open_projection_card(w))
        self._scrolled(frame, tree)
        return tree

    @staticmethod
    def _scrolled(frame, tree):
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal",
                                   command=tree.xview)
        tree.configure(yscrollcommand=vertical.set,
                       xscrollcommand=horizontal.set)
        # grid, not pack: the horizontal bar has to sit under the table and
        # beside nothing, which pack cannot express without a second frame.
        tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

    def _build_table(self, frame):

        self.tree = ttk.Treeview(frame, show="headings", selectmode="browse")
        self._stats: list = []
        self._apply_columns(MIXED_STATS + [RWAR_COLUMN])
        for name, colour in TAGS.items():
            self.tree.tag_configure(name, background=colour)

        self.tree.bind("<Double-1>", lambda _e: self.open_card())
        self.tree.bind("<Return>", lambda _e: self.open_card())
        self._scrolled(frame, self.tree)

    def _apply_columns(self, stats):
        """Point the table at the analysis columns plus this stat block."""
        if stats == self._stats:
            return
        self._stats = list(stats)
        keys = [c[0] for c in COLUMNS] + [s[0] for s in stats]
        self.tree.configure(columns=keys)
        for key, heading, width in COLUMNS:
            self.tree.heading(key, text=heading,
                              command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=width, stretch=False,
                             anchor="w" if key in ("name", "team", "scouting")
                             else "center")
        for key, heading, width, _decimals in stats:
            self.tree.heading(key, text=heading,
                              command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=width, stretch=False, anchor="center")

    def _stat_block(self, findings) -> list:
        """Which stats to show, given what the pool actually holds."""
        role = self.role.get()
        if role == "pitcher":
            return PITCHING_STATS + [RWAR_COLUMN]
        if role == "batter":
            return BATTING_STATS
        arms = any(f.subject.is_pitcher for f in findings)
        bats = any(not f.subject.is_pitcher for f in findings)
        if arms and not bats:
            return PITCHING_STATS + [RWAR_COLUMN]
        if bats and not arms:
            return BATTING_STATS
        return MIXED_STATS + [RWAR_COLUMN]

    def _build_status(self):
        self.status = tk.StringVar(value="Import an export to begin.")
        # What the last import did, on its own line: the fit's summary lands
        # in the status line a moment later and would otherwise replace it.
        self.last_import = tk.StringVar(value="")
        bar = ttk.Frame(self, padding=(10, 6))
        bar.pack(side="bottom", fill="x")
        ttk.Label(bar, textvariable=self.last_import, anchor="w").pack(fill="x")
        ttk.Label(bar, textvariable=self.status, anchor="w").pack(fill="x")

    # --- background work ----------------------------------------------------

    def _run(self, work, done, busy="Working…", on_error=None):
        """Run `work` off the UI thread; call `done(result)` back on it.

        A league-sized fit takes long enough to freeze the window, and a frozen
        window reads as a crash. `on_error` runs instead of `done` when the
        work raises, for callers that must undo something on screen.
        """
        if not self._alive:
            return
        self.status.set(busy)
        self.config(cursor="watch")
        self._busy += 1

        def worker():
            try:
                self._work.put((done, work(), None, on_error))
            except Exception as error:                       # noqa: BLE001
                self._work.put((done, None, error, on_error))

        threading.Thread(target=worker, daemon=True).start()

    def _drain(self):
        if not self._alive:
            return
        try:
            while True:
                done, result, error, on_error = self._work.get_nowait()
                self._busy -= 1
                self.config(cursor="")
                if error is not None:
                    self._complain(error)
                    if on_error is not None:
                        on_error(error)
                else:
                    done(result)
        except queue.Empty:
            pass
        self._pump = self.after(100, self._drain)

    def _complain(self, error: Exception):
        if isinstance(error, service.ScoutError):
            self.status.set(str(error))
            messagebox.showinfo(TITLE, str(error))
            return
        self.status.set(f"{type(error).__name__}: {error}")
        messagebox.showerror(TITLE, f"{error}\n\n{traceback.format_exc()}")

    # --- actions ------------------------------------------------------------

    def refresh_sources(self):
        def work():
            return service.leagues(self.db)

        def done(held):
            names = [e["league"] for e in held]
            self.league["values"] = names
            if names and not self.league.get():
                self.league.set(names[0])
            self.refresh_choices()
            if names:
                self.refresh_projections()
                self.refresh_ranking()
                self.refresh_development()
            else:
                self._clear_projections()
                self.status.set("Nothing stored yet - import an export.")

        self._run(work, done, "Reading the database…")

    def refresh_choices(self):
        """Repopulate the per-league pickers. Teams and groups both move."""
        league = self.league.get() or None

        held = service.tags(league, self.db)
        self.tag["values"] = ["(everyone)"] + [f"{t}  ({n})" for t, n in held]
        if self.tag.get() not in self.tag["values"]:
            self.tag.set("(everyone)")

        clubs = service.teams(league, self.db)
        self.team["values"] = (["(all teams)"]
                               + [f"{t}  ({n})" for t, n in clubs])
        if self.team.get() not in self.team["values"]:
            self.team.set("(all teams)")

    def import_latest(self):
        try:
            found = reports.find_latest()
        except FileNotFoundError as error:
            messagebox.showinfo(TITLE, str(error))
            return
        self._import(found.path)

    def import_file(self):
        path = filedialog.askopenfilename(
            title="Choose an OOTP report",
            filetypes=[("OOTP reports", "*.html *.htm *.tsv *.csv"),
                       ("All files", "*.*")])
        if path:
            self._import(path)

    def _import(self, path):
        """One click: read it, overwrite what it replaces, show projections.

        No confirmation. Overwriting is what the checkbox beside the button
        says will happen, and it is on because that is how this is used - a
        dialog on every import would be a second click asking the same thing.
        """
        tag = self.tag_entry.get().strip()
        replace = self.replace.get()
        prune = self.prune.get()

        def work():
            return service.import_export(path, tag=tag, replace=replace,
                                         prune_reports=prune, db=self.db)

        def done(result):
            self._said_import(
                f"{result.view_name}: {result.players} players on the "
                f"{result.scale} scale - {result.added} new, "
                f"{result.updated} updated in {result.league!r}"
                + (f", tagged {result.tag!r}" if result.tag else "")
                + (f", {result.removed} older removed" if result.removed
                   else "")
                + (f", {result.pruned_files} old report file(s) deleted "
                   f"({_size(result.pruned_bytes)})" if result.pruned_files
                   else ""))
            # Show what was just imported. The Underrated tab is a click away.
            self.tabs.select(0 if result.role != "pitcher" else 1)
            if result.skipped:
                messagebox.showinfo(
                    TITLE,
                    f"{len(result.skipped)} row(s) were not projected:\n\n"
                    + "\n".join(f"{n}: {d}" for n, d in result.skipped[:12]))
            self.league.set(result.league)
            self.refresh_sources()

        self._run(work, done, f"Reading {os.path.basename(path)}…")

    def _said_import(self, text: str):
        self.status.set(text)
        self.last_import.set("Last import: " + text)

    def refresh_all(self):
        self.refresh_projections()
        self.refresh_ranking()
        self.refresh_development()

    # --- development -------------------------------------------------------

    def _development_settings(self) -> tuple[float, str]:
        try:
            speed = float(self.dev_speed.get())
        except ValueError:
            speed = 1.0
        return (speed if speed > 0 else 1.0), (self.dev_target.get()
                                               or "default")

    def refresh_development(self):
        options = self._filters()
        speed, target = self._development_settings()

        def work():
            return service.development_outlooks(
                league=options["league"], team=options["team"],
                seen=options["seen"], speed=speed, target=target,
                db=options["db"])

        def done(table):
            self._developing = table.rows
            self._sort_development()
            self._redraw_development()
            self.development_note.set(" ".join(table.notes))
            index = self.tabs.index("end") - 1
            self.tabs.tab(index, text=f"Development ({len(table.rows)})")

        def failed(_error):
            self._developing = []
            self._redraw_development()

        self._run(work, done, "Projecting development…", on_error=failed)

    @staticmethod
    def _development_value(row, column):
        o = row.outlook
        values = {
            "name": row.name, "team": row.team, "position": row.position,
            "age": row.age, "current": o.current, "potential": o.potential,
            "gap": (None if o.current is None or o.potential is None
                    else o.potential - o.current),
            "peak": o.expected_peak, "chance": o.chance,
            "closes": o.share_closed,
            "work_ethic": row.traits.get("work_ethic"),
            "intelligence": row.traits.get("intelligence"),
            "injury": row.traits.get("injury"),
            "dev_risk": row.traits.get("dev_risk"),
            "verdict": o.verdict,
        }
        return values.get(column)

    def _sort_development(self):
        column, reverse = self._development_sort
        has = [r for r in self._developing
               if self._development_value(r, column) is not None]
        lacks = [r for r in self._developing
                 if self._development_value(r, column) is None]
        self._developing = sorted(
            has, key=lambda r: self._development_value(r, column),
            reverse=reverse) + lacks

    def sort_development(self, column: str):
        current, reverse = self._development_sort
        if column == current:
            reverse = not reverse
        else:
            reverse = column not in ("name", "team", "position", "age",
                                     "verdict")
        self._development_sort = (column, reverse)
        self._sort_development()
        self._redraw_development()

    def _redraw_development(self):
        tree = self.development_tree
        tree.delete(*tree.get_children())
        wanted = self.find.get().strip().lower()
        items = {}
        for row in self._developing:
            if wanted and wanted not in row.name.lower():
                continue
            o = row.outlook
            gap = self._development_value(row, "gap")
            tint = ""
            if o.chance is not None and gap is not None and gap > 1:
                tint = ("likely" if o.chance >= 0.6 else
                        "possible" if o.chance >= 0.3 else
                        "unlikely" if o.chance < 0.1 else "")
            item = tree.insert("", "end", tags=((tint,) if tint else ()),
                               values=(
                row.name, row.team, row.position,
                row.age if row.age is not None else "",
                f"{o.current:.0f}" if o.current is not None else "",
                f"{o.potential:.0f}" if o.potential is not None else "",
                f"{gap:+.0f}" if gap is not None else "",
                f"{o.expected_peak:.0f}" if o.expected_peak is not None
                else "",
                development.percent(o.chance),
                f"{o.share_closed:.0%}",
                (row.traits.get("work_ethic") or "").title(),
                (row.traits.get("intelligence") or "").title(),
                (row.traits.get("injury") or "").title(),
                (row.traits.get("dev_risk") or "").title(),
                o.verdict))
            items[item] = row
        self._development_items = items

    def open_development_card(self):
        tree = self.development_tree
        chosen = tree.focus() or (tree.selection() or [None])[0]
        row = self._development_items.get(chosen)
        if row is None:
            return
        lines = development.describe(
            f"{row.name} ({row.position}, {row.team or 'no team'})",
            row.outlook, row.scale)
        lines += ["", development.CAVEAT]
        messagebox.showinfo(TITLE, "\n".join(lines))

    def open_development_check(self):
        DevelopmentCheck(self)

    def refresh_projections(self):
        options = self._filters()
        wanted = {k: options[k] for k in ("league", "mode", "team", "seen",
                                          "db")}

        ranked = {k: v for k, v in options.items() if k != "role"}

        def work():
            table = service.projections(**wanted)
            # Against the overall rating. The fit needs a pool, so a list too
            # small to fit still shows its projections, just without this.
            try:
                findings = service.rank(**ranked).findings
            except service.ScoutError:
                findings = []
            return table, {f.subject.name.strip().lower(): f
                           for f in findings}

        def done(payload):
            table, comparison = payload
            self._comparison = comparison
            self._projected = {"hitters": table.hitters,
                               "pitchers": table.pitchers}
            for kind in self._projected:
                self._sort_projected(kind)
            self._redraw_projections()
            for index, kind in enumerate(PROJECTION_TABS):
                title = PROJECTION_TABS[kind][0]
                self.tabs.tab(index,
                              text=f"{title} ({len(self._projected[kind])})")

        self._run(work, done, "Projecting…",
                  on_error=lambda _e: self._clear_projections())

    def _clear_projections(self):
        self._projected = {"hitters": [], "pitchers": []}
        self._comparison = {}
        self._redraw_projections()

    def _redraw_all(self):
        self._redraw()
        self._redraw_projections()
        self._redraw_development()

    def _redraw_projections(self):
        wanted = self.find.get().strip().lower()
        for kind, tree in self.projection_trees.items():
            tree.delete(*tree.get_children())
            items = {}
            stats = PROJECTION_TABS[kind][1]
            for subject in self._projected[kind]:
                if wanted and wanted not in subject.name.lower():
                    continue
                finding = self._comparison.get(subject.name.strip().lower())
                tint = self._tint(finding.z_score) if finding else ""
                item = tree.insert("", "end", tags=((tint,) if tint else ()),
                                   values=(
                    subject.name, subject.meta.get("team", ""),
                    subject.position, subject.meta.get("age", ""),
                    f"{subject.grade:.0f}") + _comparison_cells(finding)
                    + _projection_cells(subject, stats))
                items[item] = subject
            self._projection_items[kind] = items

    def _sort_projected(self, kind):
        column, reverse = self._projection_sort[kind]
        if any(column == c[0] for c in COMPARISON):
            def key(subject, column=column):
                finding = self._comparison.get(subject.name.strip().lower())
                return _comparison_value(finding, column)
        else:
            key = _projection_key(column)
        rows = self._projected[kind]
        has = [s for s in rows if key(s) is not None]
        lacks = [s for s in rows if key(s) is None]
        # Blanks last in both directions, as on the Underrated tab.
        self._projected[kind] = sorted(has, key=key, reverse=reverse) + lacks

    def sort_projections(self, kind: str, column: str):
        current, reverse = self._projection_sort[kind]
        if column == current:
            reverse = not reverse
        else:
            reverse = column not in ("name", "team", "position", "best_position")
        self._projection_sort[kind] = (column, reverse)
        self._sort_projected(kind)
        self._redraw_projections()

    def open_projection_card(self, kind: str):
        tree = self.projection_trees[kind]
        chosen = tree.focus() or (tree.selection() or [None])[0]
        subject = self._projection_items[kind].get(chosen)
        if subject is not None:
            finding = self._comparison.get(subject.name.strip().lower())
            messagebox.showinfo(TITLE, self._card(subject, finding))

    def refresh_ranking(self):
        options = self._filters()

        def work():
            return service.rank(**options)

        def done(result):
            self._results = result.findings
            self._fill(result)

        def failed(_error):
            """Clear the table. Leaving the last pool on screen under a filter
            that did not produce it invites reading pitchers as batters."""
            self._results = []
            self._result = None
            self.tree.delete(*self.tree.get_children())
            # And move the headings to the role that was asked for, so an
            # empty table is not captioned with the previous one's stats.
            self._apply_columns(self._stat_block([]))

        self._run(work, done, "Fitting…", on_error=failed)

    def _filters(self) -> dict:
        """What the filter row currently says, as service.rank wants it.

        Not named _options: tkinter.Misc._options is real, config() calls
        it, and shadowing it breaks every widget update in the window.
        """
        try:
            floor = float(self.floor.get())
        except ValueError:
            floor = 0.0
        role = self.role.get()
        seen = self.seen.get()
        return {
            "league": self.league.get() or None,
            "mode": self.mode.get() or None,
            "role": None if role == "all" else role,
            "team": self._chosen(self.team, "(all teams)"),
            "tag": self._chosen(self.tag, "(everyone)"),
            "seen": seen if seen in service.SEEN_WINDOWS else None,
            "min_grade": floor if floor > 0 else None,
            "db": self.db,
        }

    @staticmethod
    def _chosen(box, placeholder: str) -> str | None:
        """A picker's value without the count the label carries."""
        value = box.get().strip()
        if not value or value == placeholder:
            return None
        return value.rsplit("  (", 1)[0].strip() or None

    def _fill(self, result: service.RankingResult):
        self._result = result
        self._redraw()

        summary = (f"{result.league} - {result.grade_label} - "
                   f"{result.shown} shown, fitted on {result.fitted_on}")
        for fit in result.fits:
            summary += (f"   |   {fit.group}: {fit.count} players, "
                        f"{fit.slope:+.3f} WAR per point")
        if result.notes:
            summary += "   |   " + "  ".join(result.notes)
        self.status.set(summary)

    def _redraw(self):
        """Put the findings in hand on screen, minus anything Find excludes.

        Rank numbers stay those of the full ranking: a player is the 14th most
        underrated in his league whether or not the other thirteen are on
        screen, and renumbering him 1 would say something untrue.
        """
        result = getattr(self, "_result", None)
        self.tree.delete(*self.tree.get_children())
        if result is None:
            return
        self._apply_columns(self._stat_block(result.findings))
        wanted = self.find.get().strip().lower()
        for rank, finding in enumerate(result.findings, start=1):
            subject = finding.subject
            if wanted and wanted not in subject.name.lower():
                continue
            implied = ("" if finding.implied_grade is None
                       else f"{finding.implied_grade:.0f}")
            gap = "" if finding.grade_gap is None else f"{finding.grade_gap:+.0f}"
            tint = self._tint(finding.z_score)
            self.tree.insert(
                "", "end", tags=((tint,) if tint else ()),
                values=(rank, subject.name, subject.meta.get("team", ""),
                        subject.position, subject.meta.get("age", ""),
                        f"{subject.grade:.0f}", implied, gap,
                        f"{subject.war:.2f}", f"{finding.expected_war:.2f}",
                        f"{finding.residual:+.2f}", f"{finding.z_score:.2f}",
                        finding.scouting_accuracy,
                        subject.meta.get("seen", ""))
                       + self._stat_values(finding))

    def _stat_values(self, finding) -> tuple:
        """This player's cells for the stat block on screen.

        A cell that does not apply to his role is left blank. A zero would
        read as a projection - an ERA of 0.00 for a left fielder.
        """
        subject = finding.subject
        full = statline.derive(subject.projected, subject.is_pitcher)
        out = []
        for key, _heading, _width, decimals in self._stats:
            if key == "rwar":
                out.append("" if subject.rwar is None
                           else f"{subject.rwar:.2f}")
                continue
            value = full.get(key)
            out.append(statline.format_value(key, value, decimals)
                       if value is not None else "")
        return tuple(out)

    @staticmethod
    def _stat_key(column: str):
        """One projected stat, or None when the player has no such thing."""
        def value(finding):
            if column == "rwar":
                return finding.subject.rwar
            return statline.derive(finding.subject.projected,
                                   finding.subject.is_pitcher).get(column)
        return value

    @staticmethod
    def _tint(z: float) -> str:
        if z >= spreadsheet.STRONG_Z:
            return "strong_up"
        if z >= spreadsheet.NOTABLE_Z:
            return "notable_up"
        if z <= -spreadsheet.STRONG_Z:
            return "strong_down"
        if z <= -spreadsheet.NOTABLE_Z:
            return "notable_down"
        return ""

    def sort_by(self, column: str):
        if not self._results:
            return
        numeric = {"rank": lambda f: 0, "grade": lambda f: f.subject.grade,
                   "implied": lambda f: f.implied_grade or -999,
                   "gap": lambda f: f.grade_gap or -999,
                   "war": lambda f: f.subject.war,
                   "expected": lambda f: f.expected_war,
                   "diff": lambda f: f.residual, "z": lambda f: f.z_score,
                   "age": lambda f: int(f.subject.meta.get("age") or 0)}
        text = {"name": lambda f: f.subject.name.lower(),
                "team": lambda f: (f.subject.meta.get("team") or "").lower(),
                "position": lambda f: f.subject.position,
                "scouting": lambda f: f.scouting_accuracy,
                "seen": lambda f: f.subject.meta.get("seen") or ""}
        key = numeric.get(column) or text.get(column)
        is_stat = key is None and any(column == s[0] for s in self._stats)
        if is_stat:
            key = self._stat_key(column)
        if key is None:
            return
        self._sort_reverse = (not self._sort_reverse
                              if self._sort_column == column else
                              column in numeric or is_stat)
        self._sort_column = column
        if is_stat:
            # Blanks go last in both directions. A pitcher has no OPS+, and
            # reversing the sort should not march every hitter's absent ERA to
            # the top as though the model ranked them there.
            has = [f for f in self._results if key(f) is not None]
            lacks = [f for f in self._results if key(f) is None]
            self._results = sorted(has, key=key,
                                   reverse=self._sort_reverse) + lacks
        else:
            self._results = sorted(self._results, key=key,
                                   reverse=self._sort_reverse)
        self._result = service.RankingResult(
            league=self.league.get(), mode=self.mode.get(),
            grade_label="POT" if self.mode.get() == "potential" else "OVR",
            findings=self._results, shown=len(self._results))
        self._redraw()

    def export_spreadsheet(self):
        if not self._results:
            messagebox.showinfo(TITLE, "Nothing to export yet.")
            return
        path = filedialog.asksaveasfilename(
            title="Save spreadsheet", defaultextension=".xlsx",
            initialfile="ootp-scout.xlsx",
            filetypes=[("Excel workbook", "*.xlsx"), ("CSV", "*.csv")])
        if not path:
            return
        options = self._filters()
        findings = list(self._results)

        def work():
            result = service.rank(**options)
            columns = sorted({k for f in findings for k in f.subject.ratings})
            spreadsheet.write_xlsx(path, findings, result.fits,
                                   grade_label=result.grade_label,
                                   rating_columns=columns)
            return path

        def done(written):
            self.status.set(f"Wrote {len(findings)} players to {written}")

        self._run(work, done, "Writing the spreadsheet…")

    def open_standings(self):
        """Every team's best roster, totalled into a projected record."""
        league = self.league.get() or None
        seen = self.seen.get()
        if seen not in service.SEEN_WINDOWS or seen == "any time":
            # A roster is a snapshot. Pooling every import a save has ever had
            # would put a traded player on both of his teams at once.
            seen = "newest import"

        def work():
            return service.project_standings(league=league, seen=seen,
                                             db=self.db)

        def done(table):
            lines = [f"{table.league} - projected over {table.games} games", ""]
            lines.append(f"  {'#':>2}  {'Team':<22}{'W':>4}{'L':>5}"
                         f"{'WAR':>7}{'Bat':>7}{'Arm':>7}")
            for place, team in enumerate(table.teams, start=1):
                lines.append(
                    f"  {place:>2}  {team.team[:22]:<22}{team.wins:>4.0f}"
                    f"{team.losses:>5.0f}{team.war:>7.1f}"
                    f"{team.batting_war:>7.1f}{team.pitching_war:>7.1f}")
            lines.append("")
            lines += [f"Note: {note}" for note in table.notes]
            lines.append("")
            lines.append("Every team is assumed to field its best roster and "
                         "stay healthy, so the\nspread here is narrower than "
                         "real standings run.")
            messagebox.showinfo(TITLE, "\n".join(lines))

        self._run(work, done, "Building rosters…")

    def open_card(self):
        """The projected season for the selected player, in full.

        A row in the table is an argument about a player's value; this is the
        evidence behind it - the ERA and innings, or the slash line, that the
        WAR was computed from.
        """
        chosen = self.tree.focus() or (self.tree.selection() or [None])[0]
        if not chosen:
            return
        name = self.tree.item(chosen)["values"][1]
        finding = next((f for f in getattr(self, "_results", [])
                        if f.subject.name == name), None)
        if finding is None:
            return
        messagebox.showinfo(TITLE, self._card(finding.subject, finding))

    def _card(self, subject, finding=None) -> str:
        """A player's projected season as text, with the grade argument when
        there is a ranking behind it."""
        head = [subject.name]
        where = "  ".join(part for part in (
            subject.meta.get("team", ""), subject.position,
            f"age {subject.meta.get('age')}" if subject.meta.get("age") else "",
        ) if part)
        if where:
            head.append(where)

        grade = [f"{self._grade_label()} {subject.grade:.0f}"]
        if finding is not None and finding.implied_grade is not None:
            grade.append(f"implied {finding.implied_grade:.0f}")
        if finding is not None and finding.grade_gap is not None:
            grade.append(f"({finding.grade_gap:+.0f})")
        head.append("  ".join(grade))
        if finding is not None:
            head.append(f"WAR {subject.war:.2f}   expected "
                        f"{finding.expected_war:.2f}   "
                        f"z {finding.z_score:+.2f}")
        else:
            head.append(f"WAR {subject.war:.2f}")
        if subject.rwar is not None:
            head.append(f"rWAR {subject.rwar:.2f}")
        accuracy = (finding.scouting_accuracy if finding is not None
                    else subject.meta.get("scouting_accuracy", ""))
        if accuracy:
            head.append(f"Scouting accuracy: {accuracy}")

        lines = ["", "PROJECTED SEASON"]
        pairs = statline.display(subject.projected, subject.is_pitcher)
        if pairs:
            lines += _columns(pairs)
        else:
            lines.append("  Not recorded - re-import this export to store it.")

        where = fielding.table(subject.projected)
        if where and not subject.is_pitcher:
            lines += ["", "BY POSITION   (rating, Fld, Def, WAR - best first)"]
            for position, rating, fld, defense, war in where:
                lines.append(f"  {position:<3} {rating:>5.0f} {fld:>+7.1f} "
                             f"{defense:>+7.1f} {war:>6.1f}")

        if subject.ratings:
            lines += ["", "RATINGS"]
            lines += _columns([(k, v) for k, v in subject.ratings.items() if v])

        return "\n".join(head + lines)

    def _grade_label(self) -> str:
        return "POT" if self.mode.get() == "potential" else "OVR"

    def open_history(self):
        name = _ask(self, "Player history", "Player name (or part of one):")
        if not name:
            return

        def work():
            return service.history(name, league=self.league.get() or None,
                                   db=self.db)

        def done(payload):
            rows, matches = payload
            if not rows:
                messagebox.showinfo(TITLE, f"No player matching {name!r}.")
                return
            if len(matches) > 1 and not any(
                    m["name"].strip().lower() == name.strip().lower()
                    for m in matches):
                messagebox.showinfo(
                    TITLE, "Several players match:\n\n"
                    + "\n".join(m["name"] for m in matches[:12]))
                return
            lines = [f"{rows[0]['name']}", ""]
            for row in rows:
                lines.append(
                    f"{row['seen_at'][:10]}  {row['mode']:<10} "
                    f"{(row['position'] or ''):<4} grade "
                    f"{row['grade']:.0f}  WAR {row['war']:.2f}")
            if len(rows) > 1 and rows[0]["grade"] and rows[-1]["grade"]:
                lines += ["", f"Grade {rows[0]['grade']:.0f} -> "
                              f"{rows[-1]['grade']:.0f}"]
            messagebox.showinfo(TITLE, "\n".join(lines))

        self._run(work, done, "Looking up…")

    def open_trade(self):
        give = _ask(self, "Trade", "You give up (comma separated):")
        if give is None:
            return
        get = _ask(self, "Trade", "You receive (comma separated):")
        if get is None:
            return
        options = self._filters()

        def work():
            return service.compare([n for n in give.split(",")],
                                   [n for n in get.split(",")], **options)

        def done(result):
            def side(title, findings):
                lines = [title]
                for f in findings:
                    lines.append(
                        f"   {f.subject.name:<20} {f.subject.position:<3} "
                        f"grade {f.subject.grade:.0f}   WAR "
                        f"{f.subject.war:>6.2f}   diff {f.residual:>+6.2f}")
                return lines or [title + "   (nobody)"]

            war = result["b_war"] - result["a_war"]
            gap = result["b_gap"] - result["a_gap"]
            lines = (side("YOU GIVE UP", result["a"]) + [""]
                     + side("YOU RECEIVE", result["b"]) + ["",
                     f"Projected WAR      {war:+.2f}",
                     f"Versus the grades  {gap:+.2f}", "",
                     "Production only - no salaries are recorded, so this is "
                     "not surplus value."])
            messagebox.showinfo(TITLE, "\n".join(lines))

        self._run(work, done, "Weighing…")


class DevelopmentCheck(tk.Toplevel):
    """Type a player's numbers in and see his chance - no import needed."""

    TOOLS = ("Contact", "Gap", "Power", "Eye", "Avoid K")

    def __init__(self, parent: "ScoutWindow"):
        super().__init__(parent)
        self.title("Check a player")
        self.parent = parent
        body = ttk.Frame(self, padding=12)
        body.pack(fill="both", expand=True)
        self.entries: dict[str, ttk.Entry] = {}

        def entry(row, label, key, width=8, column=0):
            ttk.Label(body, text=label).grid(row=row, column=column,
                                             sticky="w", pady=2)
            widget = ttk.Entry(body, width=width)
            widget.grid(row=row, column=column + 1, sticky="w", padx=(4, 12))
            self.entries[key] = widget

        entry(0, "Age (years)", "years")
        entry(0, "and days", "days", column=2)
        entry(1, "Overall now", "ovr")
        entry(1, "Potential", "pot", column=2)
        ttk.Label(body, text="Tools, now / potential (optional; for a "
                             "pitcher use Stuff, Movement, Control)").grid(
            row=2, column=0, columnspan=4, sticky="w", pady=(8, 2))
        for index, tool in enumerate(self.TOOLS):
            entry(3 + index, tool, f"now {tool}")
            entry(3 + index, "/", f"pot {tool}", column=2)
        self.choices: dict[str, ttk.Combobox] = {}
        row = 3 + len(self.TOOLS)
        for label, key, values in (
                ("Work ethic", "work_ethic", ("", "high", "normal", "low")),
                ("Intelligence", "intelligence", ("", "high", "normal",
                                                  "low")),
                ("Injury proneness", "injury", ("",) + tuple(
                    development.INJURY)),
                ("Development risk", "dev_risk", ("",) + tuple(
                    development.DEV_RISK)),
                ("Scouting accuracy", "scouting", ("",) + tuple(
                    s.title() for s in development.SCOUTING))):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w",
                                             pady=2)
            box = ttk.Combobox(body, width=12, state="readonly", values=values)
            box.grid(row=row, column=1, columnspan=2, sticky="w", padx=(4, 0))
            self.choices[key] = box
            row += 1
        ttk.Button(body, text="Check", command=self.check).grid(
            row=row, column=0, pady=(10, 0), sticky="w")
        self.result = tk.Text(body, width=64, height=16, wrap="word")
        self.result.grid(row=row + 1, column=0, columnspan=4, pady=(8, 0))

    def _number(self, key):
        text = self.entries[key].get().strip()
        try:
            return float(text) if text else None
        except ValueError:
            return None

    def check(self):
        years = self._number("years")
        if years is None:
            self._show("Enter his age.")
            return
        age = years + (self._number("days") or 0) / 365.0
        tools = [(tool, self._number(f"now {tool}"), self._number(f"pot {tool}"))
                 for tool in self.TOOLS]
        tools = [t for t in tools if t[1] is not None and t[2] is not None]
        traits = {k: self.choices[k].get() for k in
                  ("work_ethic", "intelligence", "injury", "dev_risk")
                  if self.choices[k].get()}
        speed, target = self.parent._development_settings()
        view = development.outlook(
            age, current=self._number("ovr"), potential=self._number("pot"),
            tools=tools, traits=traits,
            scouting=self.choices["scouting"].get() or None,
            speed=speed, target=target)
        self._show("\n".join(development.describe("Player", view)
                             + ["", development.CAVEAT]))

    def _show(self, text):
        self.result.delete("1.0", "end")
        self.result.insert("1.0", text)


def _columns(pairs, per_row: int = 6) -> list[str]:
    """Label/value pairs laid out in even columns.

    A message box is a monospace-less wall of text otherwise, and a stat line
    read as one long run of numbers is worse than no stat line.
    """
    width = max((len(label) for label, _v in pairs), default=0)
    width = max(width, max((len(str(value)) for _l, value in pairs), default=0))
    lines = []
    for start in range(0, len(pairs), per_row):
        chunk = pairs[start:start + per_row]
        lines.append("  " + "  ".join(f"{label:>{width}}" for label, _v in chunk))
        lines.append("  " + "  ".join(f"{value:>{width}}" for _l, value in chunk))
        lines.append("")
    return lines[:-1] if lines else lines


def _comparison_value(finding, column: str):
    if finding is None:
        return None
    return {"implied": finding.implied_grade, "gap": finding.grade_gap,
            "expected": finding.expected_war, "diff": finding.residual,
            "z": finding.z_score}[column]


def _comparison_cells(finding) -> tuple:
    """His projection against his overall rating, blank when unranked."""
    out = []
    for key, _heading, _width, form in COMPARISON:
        value = _comparison_value(finding, key)
        text = "" if value is None else form.format(value)
        if text[:1] == "-" and not text.strip("-+0."):
            text = "+" + text[1:] if "+" in form else text[1:]
        out.append(text)
    return tuple(out)


def _projection_cells(subject, stats) -> tuple:
    """One player's projected stats, blank where the model has none."""
    full = statline.derive(subject.projected, subject.is_pitcher)
    best = fielding.best_position(subject.projected)
    out = []
    for key, _heading, _width, decimals in stats:
        if key == "best_position":
            out.append(best[0] if best else "")
            continue
        if key == "best_war":
            value = best[1] if best else None
        else:
            value = subject.war if key == "war" else full.get(key)
        out.append("" if value is None
                   else statline.format_value(key, value, decimals))
    return tuple(out)


def _projection_key(column: str):
    """How to sort a Projections tab by one of its columns."""
    text = {"name": lambda s: s.name.lower(),
            "team": lambda s: (s.meta.get("team") or "").lower(),
            "position": lambda s: s.position}
    if column in text:
        return text[column]
    if column == "grade":
        return lambda s: s.grade
    if column == "war":
        return lambda s: s.war
    if column == "age":
        return lambda s: int(s.meta.get("age") or 0)
    if column == "best_position":
        return lambda s: (fielding.best_position(s.projected) or ("",))[0] or None
    if column == "best_war":
        return lambda s: (fielding.best_position(s.projected) or (None, None))[1]
    return lambda s: statline.derive(s.projected, s.is_pitcher).get(column)


def _size(count: int) -> str:
    for unit in ("bytes", "KB", "MB"):
        if count < 1024 or unit == "MB":
            return (f"{count} {unit}" if unit == "bytes"
                    else f"{count:.1f} {unit}")
        count /= 1024
    return f"{count:.1f} MB"


def _ask(parent, title, prompt) -> str | None:
    from tkinter import simpledialog
    return simpledialog.askstring(title, prompt, parent=parent)


def main(db: str | None = None) -> int:
    ScoutWindow(db).mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
