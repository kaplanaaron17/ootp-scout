"""The window, driven the way a person drives it.

These exist because of one bug. A method here was called `_options`, which is
also a private method of `tkinter.Misc` that `config()` calls on every widget
update. Overriding it meant the window opened, looked completely normal, and
did nothing at all - every button raised deep inside tkinter, into a callback
handler that writes to stderr, which a windowed .exe does not have. Importing
the module and constructing the window both passed. Only pressing a button
found it.
"""

import gc
import os
import tempfile
import time
import unittest

try:
    import tkinter
    from tkinter import messagebox
    _root = tkinter.Tk()
    _root.destroy()
    HAS_DISPLAY = True
except Exception:                                            # noqa: BLE001
    HAS_DISPLAY = False

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
BATTERS = os.path.join(FIXTURES, "pool_batters.tsv")
ORGS = os.path.join(FIXTURES, "pool_batters_orgs.tsv")
PITCHERS = os.path.join(FIXTURES, "groundfly_pitchers.tsv")


@unittest.skipUnless(HAS_DISPLAY, "no display to open a window on")
class NamesTest(unittest.TestCase):
    def test_nothing_shadows_tkinter(self):
        """A window method may not take a name tkinter already uses.

        `dir(Tk)` is every name the toolkit reaches for internally. Colliding
        with one does not fail loudly - it fails in whatever tkinter was doing
        at the time, which is nowhere near the code that caused it.
        """
        from ootp_scout import gui
        theirs = set(dir(tkinter.Tk))
        ours = {name for name in vars(gui.ScoutWindow)
                if not name.startswith("__")}
        self.assertEqual(sorted(ours & theirs), [])


@unittest.skipUnless(HAS_DISPLAY, "no display to open a window on")
class WindowTest(unittest.TestCase):
    def setUp(self):
        from ootp_scout import gui
        self.gui = gui
        self.folder = tempfile.TemporaryDirectory()
        self.said = []
        self._info, self._error = messagebox.showinfo, messagebox.showerror
        messagebox.showinfo = lambda t, m, **k: self.said.append(("info", m))
        messagebox.showerror = lambda t, m, **k: self.said.append(("error", m))
        self.window = gui.ScoutWindow(
            db=os.path.join(self.folder.name, "window.db"))
        self.settle()

    def tearDown(self):
        messagebox.showinfo, messagebox.showerror = self._info, self._error
        # Let queued work land first. A worker thread holding the last
        # reference to the window would otherwise free Tk from the wrong
        # thread, which aborts the whole test process rather than failing.
        self.pump(5.0, until=lambda: self.window._busy == 0)
        self.window.destroy()
        self.window = None
        gc.collect()
        self.folder.cleanup()

    def pump(self, seconds=8.0, until=None):
        """Run the event loop, so queued background work lands."""
        end = time.time() + seconds
        while time.time() < end:
            self.window.update()
            if until is not None and until():
                return
            time.sleep(0.02)

    def settle(self, seconds=8.0):
        """Wait for the window to finish whatever it has started.

        Not a fixed sleep: the window reads the database on a timer and then
        off-thread, so how long that takes depends on the machine and on what
        else the suite is doing. Waiting on the window's own idea of being
        busy is the only version of this that does not go flaky under load.
        """
        self.pump(seconds, until=lambda: (
            self.window._busy == 0
            and self.window.status.get() != "Import an export to begin."
            and not self.window.status.get().startswith("Reading")))

    def rows(self):
        return self.window.tree.get_children()

    def headings(self):
        return [self.window.tree.heading(c)["text"]
                for c in self.window.tree["columns"]]

    def test_an_empty_database_says_so_rather_than_looking_broken(self):
        self.assertIn("Nothing stored", self.window.status.get())
        self.assertEqual(self.rows(), ())

    def test_importing_fills_the_table(self):
        self.window._import(BATTERS)
        self.settle()
        self.assertEqual(len(self.rows()), 41)
        self.assertEqual(self.window.league.get(), "default")
        self.assertEqual(self.said, [])

    def test_the_most_underrated_player_is_first(self):
        self.window._import(BATTERS)
        self.settle()
        first = self.window.tree.item(self.rows()[0])["values"]
        self.assertIn("Sleeper Sam", first)

    def test_extremes_are_tinted_and_the_middle_is_not(self):
        self.window._import(BATTERS)
        self.settle()
        tags = [self.window.tree.item(r)["tags"] for r in self.rows()]
        flat = [t[0] for t in tags if t]
        self.assertIn("strong_up", flat)
        self.assertLess(len(flat), len(tags))

    def test_a_grade_floor_narrows_the_pool(self):
        self.window._import(BATTERS)
        self.settle()
        everyone = len(self.rows())
        self.window.floor.set(45)
        self.window.refresh_ranking()
        self.settle()
        self.assertLess(len(self.rows()), everyone)

    def test_sorting_by_a_column_reorders(self):
        self.window._import(BATTERS)
        self.settle()
        before = [self.window.tree.item(r)["values"][1] for r in self.rows()]
        self.window.sort_by("name")
        after = [self.window.tree.item(r)["values"][1] for r in self.rows()]
        self.assertNotEqual(before, after)
        self.assertEqual(sorted(after), after)

    def test_a_filter_matching_nobody_complains_instead_of_raising(self):
        self.window._import(BATTERS)
        self.settle()
        self.window.floor.set(99)
        self.window.refresh_ranking()
        self.settle()
        self.assertTrue(self.said)
        self.assertEqual(self.said[0][0], "info")

    def test_the_team_picker_lists_the_clubs_held(self):
        self.window._import(ORGS)
        self.settle()
        values = list(self.window.team["values"])
        self.assertEqual(values[0], "(all teams)")
        self.assertTrue(any("Louisville Bats" in v for v in values))

    def test_choosing_a_club_narrows_the_table_to_it(self):
        self.window._import(ORGS)
        self.settle()
        everyone = len(self.rows())
        club = next(v for v in self.window.team["values"]
                    if v.startswith("Louisville"))
        self.window.team.set(club)
        self.window.refresh_ranking()
        self.settle()
        self.assertLess(len(self.rows()), everyone)
        clubs = {self.window.tree.item(r)["values"][2] for r in self.rows()}
        self.assertEqual(clubs, {"Louisville Bats"})

    def test_the_count_on_a_picker_is_not_sent_as_a_filter(self):
        """The pickers read 'Louisville Bats  (14)'; the filter is the name."""
        self.window.team.set("Louisville Bats  (14)")
        self.assertEqual(self.window._filters()["team"], "Louisville Bats")
        self.window.team.set("(all teams)")
        self.assertIsNone(self.window._filters()["team"])

    def test_find_hides_rows_without_refitting(self):
        self.window._import(BATTERS)
        self.settle()
        everyone = len(self.rows())
        self.window.find.insert(0, "sleeper")
        self.window._redraw()
        self.assertEqual(len(self.rows()), 1)
        self.assertIn("Sleeper Sam",
                      self.window.tree.item(self.rows()[0])["values"])
        self.window.find.delete(0, "end")
        self.window._redraw()
        self.assertEqual(len(self.rows()), everyone)

    def test_find_keeps_the_rank_a_player_actually_holds(self):
        """Showing one player must not renumber him as the most underrated."""
        self.window._import(BATTERS)
        self.settle()
        third = self.window.tree.item(self.rows()[2])["values"][1]
        self.window.find.insert(0, third)
        self.window._redraw()
        self.assertEqual(self.window.tree.item(self.rows()[0])["values"][0], 3)

    def test_the_seen_date_is_shown(self):
        self.window._import(BATTERS)
        self.settle()
        row = self.window.tree.item(self.rows()[0])["values"]
        seen = row[self.headings().index("Seen")]
        self.assertRegex(str(seen), r"^\d{4}-\d{2}-\d{2}$")

    def test_the_seen_picker_offers_the_service_windows(self):
        from ootp_scout import service
        self.assertEqual(list(self.window.seen["values"]),
                         list(service.SEEN_WINDOWS))

    def test_a_card_shows_the_projected_season(self):
        self.window._import(BATTERS)
        self.settle()
        self.window.tree.focus(self.rows()[0])
        self.said.clear()
        self.window.open_card()
        card = self.said[0][1]
        self.assertIn("Sleeper Sam", card)
        self.assertIn("PROJECTED SEASON", card)
        for wanted in ("PA", "AVG", "OBP", "SLG", "OPS+"):
            self.assertIn(wanted, card)

    def test_a_pitchers_card_shows_era_and_innings(self):
        self.window._import(PITCHERS)
        self.settle()
        self.window.tree.focus(self.rows()[0])
        self.said.clear()
        self.window.open_card()
        card = self.said[0][1]
        for wanted in ("IP", "ERA", "FIP", "WHIP", "K/9"):
            self.assertIn(wanted, card)

    def test_a_card_also_shows_the_grade_argument_and_the_ratings(self):
        self.window._import(BATTERS)
        self.settle()
        self.window.tree.focus(self.rows()[0])
        self.said.clear()
        self.window.open_card()
        card = self.said[0][1]
        self.assertIn("OVR", card)
        self.assertIn("implied", card)
        self.assertIn("RATINGS", card)

    def test_a_card_says_so_when_no_line_was_stored(self):
        from ootp_scout import database

        self.window._import(BATTERS)
        self.settle()
        connection = database.connect(self.window.db)
        connection.execute("UPDATE observations SET projected = NULL")
        connection.commit()
        connection.close()
        self.window.refresh_ranking()
        self.settle()
        self.window.tree.focus(self.rows()[0])
        self.said.clear()
        self.window.open_card()
        self.assertIn("Not recorded", self.said[0][1])

    def test_a_card_with_nothing_selected_does_nothing(self):
        self.window._import(BATTERS)
        self.settle()
        self.window.tree.selection_remove(*self.rows())
        self.window.tree.focus("")
        self.said.clear()
        self.window.open_card()
        self.assertEqual(self.said, [])

    def test_the_standings_button_builds_a_table(self):
        self.window._import(ORGS)
        self.settle()
        self.said.clear()
        self.window.open_standings()
        self.settle()
        table = self.said[0][1]
        self.assertIn("projected over 162 games", table)
        self.assertIn("Louisville Bats", table)

    def test_standings_without_teams_complain_rather_than_showing_zeros(self):
        self.window._import(BATTERS)
        self.settle()
        self.said.clear()
        self.window.open_standings()
        self.settle()
        self.assertIn("ORG", self.said[0][1])

    def test_the_stat_columns_follow_the_role(self):
        self.window._import(BATTERS)

        self.settle()
        self.window.role.set("batter")
        self.window.refresh_ranking()
        self.settle()
        headings = self.headings()
        for wanted in ("PA", "HR", "AVG", "OBP", "SLG", "ISO", "wOBA",
                       "wRC+", "BB%", "K%"):
            self.assertIn(wanted, headings)
        self.assertNotIn("ERA", headings)

    def test_a_pitching_pool_shows_pitching_stats(self):
        self.window._import(PITCHERS)
        self.settle()
        self.window.role.set("pitcher")
        self.window.refresh_ranking()
        self.settle()
        headings = self.headings()
        for wanted in ("GS", "IP", "ERA", "FIP", "WHIP", "HR/9", "K%",
                       "BB%", "WAR/200", "rWAR"):
            self.assertIn(wanted, headings)
        self.assertNotIn("OBP", headings)

    def test_a_mixed_pool_shows_what_reads_side_by_side(self):
        self.window._import(BATTERS)
        self.settle()
        self.window._import(PITCHERS)
        self.settle()
        self.window.role.set("all")
        self.window.refresh_ranking()
        self.settle()
        headings = self.headings()
        for wanted in ("PA", "IP", "wRC+", "ERA", "WAR/200"):
            self.assertIn(wanted, headings)

    def test_the_values_land_under_their_headings(self):
        self.window._import(BATTERS)
        self.settle()
        self.window.role.set("batter")
        self.window.refresh_ranking()
        self.settle()
        headings = self.headings()
        row = self.window.tree.item(self.rows()[0])["values"]
        self.assertEqual(str(row[headings.index("PA")]), "600")
        self.assertTrue(str(row[headings.index("AVG")]).startswith("."))

    def test_a_cell_that_does_not_apply_is_blank_not_zero(self):
        """An ERA of 0.00 for a left fielder would read as a projection."""
        self.window._import(BATTERS)
        self.settle()
        self.window._import(PITCHERS)
        self.settle()
        self.window.role.set("all")
        self.window.refresh_ranking()
        self.settle()
        headings = self.headings()
        for item in self.rows():
            row = self.window.tree.item(item)["values"]
            era = str(row[headings.index("ERA")]).strip()
            appearances = str(row[headings.index("PA")]).strip()
            self.assertFalse(era and appearances,
                             "a player cannot have both an ERA and a PA count")

    def test_sorting_on_a_stat_puts_blanks_last(self):
        self.window._import(BATTERS)
        self.settle()
        self.window._import(PITCHERS)
        self.settle()
        self.window.role.set("all")
        self.window.refresh_ranking()
        self.settle()
        self.window.sort_by("era")
        headings = self.headings()
        column = headings.index("ERA")
        values = [str(self.window.tree.item(r)["values"][column]).strip()
                  for r in self.rows()]
        filled = [index for index, v in enumerate(values) if v]
        blank = [index for index, v in enumerate(values) if not v]
        self.assertTrue(filled and blank)
        self.assertLess(max(filled), min(blank))

    def test_a_failed_refresh_clears_the_table(self):
        """Stale rows under a filter that did not produce them read as a lie.

        Import pitchers only, ask for batters: the complaint is right, but the
        pitchers must not stay on screen beside a Role of 'batter'.
        """
        self.window._import(PITCHERS)
        self.settle()
        self.assertTrue(self.rows())
        self.window.role.set("batter")
        self.said.clear()
        self.window.refresh_ranking()
        self.settle()
        self.assertTrue(self.said)
        self.assertEqual(self.rows(), ())

    def test_and_the_complaint_names_the_role(self):
        self.window._import(PITCHERS)
        self.settle()
        self.window.role.set("batter")
        self.said.clear()
        self.window.refresh_ranking()
        self.settle()
        self.assertIn("batters", self.said[0][1])

    def test_every_toolbar_button_survives_being_pressed(self):
        """The bug this file exists for broke on `config`, not on the work.

        So press the things that only touch widgets, and assert nothing lands
        in the error dialog - a traceback there is the failure signature.
        """
        self.window._import(BATTERS)
        self.settle()
        self.window.refresh_sources()
        self.settle()
        self.window.refresh_choices()
        self.window.refresh_ranking()
        self.settle()
        self.assertEqual([k for k, _m in self.said if k == "error"], [])

    # --- the Projections tabs and one-click import ---------------------------

    def projection_rows(self, kind):
        tree = self.window.projection_trees[kind]
        return [tree.item(i)["values"] for i in tree.get_children()]

    def projection_headings(self, kind):
        tree = self.window.projection_trees[kind]
        return [tree.heading(c)["text"] for c in tree["columns"]]

    def test_an_import_lands_on_the_hitting_projections(self):
        self.window._import(BATTERS)
        self.settle()
        self.assertEqual(len(self.projection_rows("hitters")), 41)
        self.assertEqual(self.window.tabs.index("current"), 0)
        self.assertIn("(41)", self.window.tabs.tab(0, "text"))

    def test_a_pitching_import_lands_on_the_pitching_projections(self):
        self.window._import(PITCHERS)
        self.settle()
        self.assertEqual(len(self.projection_rows("pitchers")), 5)
        self.assertEqual(self.window.tabs.index("current"), 1)

    def test_the_hitting_tab_carries_wrc_plus_war_and_fielding(self):
        headings = self.projection_headings("hitters")
        for wanted in ("wRC+", "Bat", "BsR", "Fld", "PosAdj", "Def", "WAR"):
            self.assertIn(wanted, headings)

    def test_the_pitching_tab_carries_era_starts_and_innings(self):
        headings = self.projection_headings("pitchers")
        for wanted in ("ERA", "GS", "IP", "FIP", "WAR"):
            self.assertIn(wanted, headings)

    def test_the_development_tab_and_the_check_by_hand(self):
        """Current alone says what is missing; the by-hand check answers."""
        self.window._import(BATTERS)
        self.settle()
        self.pump(3.0, until=lambda: self.window._busy == 0)
        self.assertIn("potential", self.window.development_note.get())
        self.assertEqual(self.window.development_tree.get_children(), ())

        self.window.open_development_check()
        check = next(w for w in self.window.winfo_children()
                     if isinstance(w, self.gui.DevelopmentCheck))
        for key, value in (("years", "24"), ("days", "305"), ("ovr", "39"),
                           ("pot", "56"), ("now Contact", "45"),
                           ("pot Contact", "60")):
            check.entries[key].insert(0, value)
        check.choices["dev_risk"].set("low")
        check.check()
        shown = check.result.get("1.0", "end")
        self.assertIn("Chance to reach his potential", shown)
        self.assertIn("Contact", shown)
        check.destroy()

    def test_the_tabs_carry_the_splits(self):
        self.window._import(BATTERS)
        self.settle()
        self.window._import(PITCHERS)
        self.settle()
        for kind, columns in (("hitters", ("wRC+ vL", "wRC+ vR", "WAR splits")),
                              ("pitchers", ("ERA vL", "ERA vR", "WAR splits"))):
            headings = self.projection_headings(kind)
            first = self.projection_rows(kind)[0]
            for column in columns:
                self.assertIn(column, headings)
                self.assertNotEqual(str(first[headings.index(column)]).strip(),
                                    "")

    def test_fielding_at_every_position_reaches_the_tab_and_card(self):
        from tests.test_fielding import SPREAD, with_positions
        path = with_positions(self.folder.name, lambda p: SPREAD)
        self.window._import(path)
        self.settle()
        headings = self.projection_headings("hitters")
        first = self.projection_rows("hitters")[0]
        self.assertEqual(first[headings.index("Best pos")], "SS")
        self.assertNotEqual(str(first[headings.index("WAR there")]), "")
        tree = self.window.projection_trees["hitters"]
        tree.focus(tree.get_children()[0])
        self.said.clear()
        self.window.open_projection_card("hitters")
        self.assertIn("BY POSITION", self.said[0][1])

    def test_projections_are_measured_against_the_overall_rating(self):
        """The Underrated comparison, on the projection tabs."""
        self.window._import(BATTERS)
        self.settle()
        headings = self.projection_headings("hitters")
        for wanted in ("Implied", "+/-", "Exp WAR", "Diff", "z"):
            self.assertIn(wanted, headings)
        rows = {r[0]: r for r in self.projection_rows("hitters")}
        sam = rows["Sleeper Sam"]
        self.assertGreater(float(sam[headings.index("Diff")]), 0)
        self.assertGreater(int(sam[headings.index("+/-")]), 0)
        tree = self.window.projection_trees["hitters"]
        tints = {tree.item(i)["values"][0]: tree.item(i)["tags"]
                 for i in tree.get_children()}
        self.assertIn("strong_up", tints["Sleeper Sam"])

    def test_sorting_the_projections_by_diff(self):
        self.window._import(BATTERS)
        self.settle()
        self.window.sort_projections("hitters", "diff")
        column = self.projection_headings("hitters").index("Diff")
        values = [float(r[column]) for r in self.projection_rows("hitters")]
        self.assertEqual(values, sorted(values, reverse=True))
        self.assertEqual(self.projection_rows("hitters")[0][0], "Sleeper Sam")

    def test_the_projection_card_carries_the_comparison(self):
        self.window._import(BATTERS)
        self.settle()
        tree = self.window.projection_trees["hitters"]
        tree.focus(tree.get_children()[0])
        self.said.clear()
        self.window.open_projection_card("hitters")
        self.assertIn("implied", self.said[0][1])
        self.assertIn("expected", self.said[0][1])

    def test_projections_are_filled_in_and_best_first(self):
        self.window._import(BATTERS)
        self.settle()
        headings = self.projection_headings("hitters")
        rows = self.projection_rows("hitters")
        war = [float(r[headings.index("WAR")]) for r in rows]
        self.assertEqual(war, sorted(war, reverse=True))
        first = rows[0]
        for column in ("wRC+", "Fld", "Def"):
            self.assertNotEqual(str(first[headings.index(column)]).strip(), "")

    def test_a_projection_column_sorts(self):
        self.window._import(BATTERS)
        self.settle()
        self.window.sort_projections("hitters", "wrc_plus")
        column = self.projection_headings("hitters").index("wRC+")
        values = [float(r[column]) for r in self.projection_rows("hitters")]
        self.assertEqual(values, sorted(values, reverse=True))
        self.window.sort_projections("hitters", "wrc_plus")
        values = [float(r[column]) for r in self.projection_rows("hitters")]
        self.assertEqual(values, sorted(values))

    def test_find_narrows_the_projections_too(self):
        self.window._import(BATTERS)
        self.settle()
        self.window.find.insert(0, "sleeper")
        self.window._redraw_all()
        self.assertEqual(len(self.projection_rows("hitters")), 1)

    def test_a_projection_row_opens_a_card(self):
        self.window._import(BATTERS)
        self.settle()
        tree = self.window.projection_trees["hitters"]
        tree.focus(tree.get_children()[0])
        self.said.clear()
        self.window.open_projection_card("hitters")
        card = self.said[0][1]
        self.assertIn("PROJECTED SEASON", card)
        self.assertIn("Def", card)

    def test_overwriting_is_on_and_asks_nothing(self):
        """One click: no confirmation dialog stands between import and table."""
        self.assertTrue(self.window.replace.get())
        self.assertTrue(self.window.prune.get())
        asked = []
        real = messagebox.askyesno
        messagebox.askyesno = lambda *a, **k: asked.append(a) or False
        try:
            self.window._import(BATTERS)
            self.settle()
        finally:
            messagebox.askyesno = real
        self.assertEqual(asked, [])
        self.assertEqual(len(self.projection_rows("hitters")), 41)

    def test_an_overwrite_drops_the_previous_list(self):
        from ootp_scout import database

        self.window._import(BATTERS)
        self.settle()
        connection = database.connect(self.window.db)
        connection.execute("UPDATE observations SET seen_at = "
                           "'2020-01-01T00:00:00+00:00'")
        connection.commit()
        connection.close()
        with open(BATTERS, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        short = os.path.join(self.folder.name, "short.tsv")
        with open(short, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines[:8]) + "\n")
        self.window._import(short)
        self.settle()
        self.assertEqual(len(self.projection_rows("hitters")), 7)
        self.assertIn("older removed", self.window.last_import.get())


@unittest.skipUnless(HAS_DISPLAY, "no display to open a window on")
class SelfCheckTest(unittest.TestCase):
    """`OOTP-Scout.exe --self-check` is what a stranger runs when the window
    misbehaves, so it has to keep working when nothing else does."""

    def setUp(self):
        import run_gui
        self.run_gui = run_gui
        self.folder = tempfile.TemporaryDirectory()
        self.out = os.path.join(self.folder.name, "check.txt")

    def tearDown(self):
        gc.collect()
        self.folder.cleanup()

    def read(self):
        with open(self.out, encoding="utf-8") as handle:
            return handle.read()

    def test_passes_on_a_healthy_build(self):
        self.assertEqual(self.run_gui.self_check(self.out), 0)
        report = self.read()
        self.assertNotIn("FAIL", report)
        self.assertIn("the window opens", report)

    def test_it_says_where_the_database_would_be(self):
        self.run_gui.self_check(self.out)
        self.assertIn("database would be:", self.read())

    def test_it_catches_a_shadowed_tkinter_name(self):
        """The bug it was written for. Put it back, and it must fail."""
        from ootp_scout import gui
        gui.ScoutWindow._options = lambda self: {}
        try:
            self.assertEqual(self.run_gui.self_check(self.out), 1)
            report = self.read()
            self.assertIn("FAIL", report)
            self.assertIn("_options", report)
        finally:
            del gui.ScoutWindow._options


if __name__ == "__main__":
    unittest.main()
