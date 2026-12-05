"""Will he reach his potential? The model, the import and the commands."""

import contextlib
import io
import os
import tempfile
import unittest

from ootp_scout import cli, development, service

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
BATTERS = os.path.join(FIXTURES, "pool_batters.tsv")

# Jesse Banner, as his ratings screen showed him: 24 years and 305 days,
# OVR 39 / POT 56, five batting tools well short of their potentials.
BANNER_AGE = 24 + 305 / 365
BANNER_TOOLS = [("Contact", 45, 60), ("Avoid K", 40, 65), ("Gap", 40, 50),
                ("Power", 40, 55), ("Eye", 40, 50)]


class CurveTest(unittest.TestCase):
    def test_development_shrinks_with_age(self):
        shares = [development.outlook(age, current=40, potential=55)
                  .share_closed for age in range(18, 30)]
        self.assertEqual(shares, sorted(shares, reverse=True))
        self.assertGreater(shares[0], 0.85)
        self.assertEqual(shares[-1], 0.0)

    def test_the_chance_shrinks_with_age_and_with_the_gap(self):
        by_age = [development.outlook(a + 0.5, current=40, potential=55).chance
                  for a in range(19, 28)]
        self.assertEqual(by_age, sorted(by_age, reverse=True))
        by_gap = [development.outlook(21.5, current=40, potential=40 + g)
                  .chance for g in (0, 5, 10, 20, 30)]
        self.assertEqual(by_gap, sorted(by_gap, reverse=True))

    def test_a_player_at_his_potential_has_reached_it(self):
        view = development.outlook(30, current=55, potential=55)
        self.assertGreater(view.chance, 0.5)
        self.assertEqual(view.verdict, "Already there")

    def test_past_the_end_nothing_moves(self):
        view = development.outlook(29, current=40, potential=60)
        self.assertEqual(view.share_closed, 0.0)
        self.assertAlmostEqual(view.expected_peak, 40)
        self.assertIn("Done developing", view.verdict)

    def test_work_ethic_and_settings_help(self):
        plain = development.outlook(22.5, current=40, potential=55)
        driven = development.outlook(22.5, current=40, potential=55,
                                     traits={"work_ethic": "high",
                                             "intelligence": "high"})
        lazy = development.outlook(22.5, current=40, potential=55,
                                   traits={"work_ethic": "low"})
        later = development.outlook(22.5, current=40, potential=55,
                                    target="older")
        self.assertGreater(driven.chance, plain.chance)
        self.assertLess(lazy.chance, plain.chance)
        self.assertGreater(later.chance, plain.chance)

    def test_scales_agree(self):
        """The same player on two scales gets the same chance."""
        on_2080 = development.outlook(22.5, current=40, potential=60)
        on_100 = development.outlook(
            22.5, current=development.from_2080(40, "1 to 100"),
            potential=development.from_2080(60, "1 to 100"),
            scale="1 to 100")
        self.assertAlmostEqual(on_2080.chance, on_100.chance, places=6)

    def test_banner(self):
        """Nearly 25 with a 17-point gap: real growth left, not all of it."""
        view = development.outlook(BANNER_AGE, current=39, potential=56,
                                   tools=BANNER_TOOLS,
                                   traits={"dev_risk": "low"},
                                   scouting="Very High")
        self.assertLess(view.chance, 0.05)
        self.assertTrue(41 < view.expected_peak < 47)
        self.assertEqual(len(view.tools), 5)
        self.assertIn("Too old", view.verdict)
        self.assertEqual(development.percent(view.chance), "<1%")


class TraitsTest(unittest.TestCase):
    def test_words_letters_and_numbers(self):
        self.assertEqual(development.read_traits(
            {"WE": "High", "INT": "L", "Prone": "Fragile",
             "Dev Risk": "Medium"}),
            {"work_ethic": "high", "intelligence": "low",
             "injury": "fragile", "dev_risk": "medium"})
        self.assertEqual(development.read_traits({"WE": "75", "INT": "50"}),
                         {"work_ethic": "high", "intelligence": "normal"})
        self.assertEqual(development.read_traits({"WE": "-", "OVR": "50"}), {})


def _write(path, headers, rows):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\t".join(headers) + "\n")
        for row in rows:
            handle.write("\t".join(row) + "\n")


class ServiceTest(unittest.TestCase):
    """Current and potential imports, joined by player."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.folder.name, "dev.db")
        with open(BATTERS, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        headers = lines[0].split("\t")
        rows = [line.split("\t") for line in lines[1:] if line.strip()]
        current = os.path.join(self.folder.name, "current.tsv")
        _write(current, headers + ["WE", "INT"],
               [r + ["High" if i == 0 else "Normal", "Normal"]
                for i, r in enumerate(rows)])
        at = {h: i for i, h in enumerate(headers)}
        potential_headers = ["POS", "#", "Name", "Inf", "Age", "B", "T", "POT",
                             "CON P", "GAP P", "POW P", "EYE P", "K P", "SPE",
                             "STE", "RUN", "DEF", "SctAcc"]

        def raised(value):
            return str(min(80, int(value) + 10))

        potential = os.path.join(self.folder.name, "potential.tsv")
        _write(potential, potential_headers, [
            [r[at["POS"]], r[at["#"]], r[at["Name"]], r[at["Inf"]],
             r[at["Age"]], r[at["B"]], r[at["T"]], raised(r[at["OVR"]]),
             raised(r[at["CON"]]), raised(r[at["GAP"]]), raised(r[at["POW"]]),
             raised(r[at["EYE"]]), raised(r[at["K's"]]), r[at["SPE"]],
             r[at["STE"]], r[at["SPE"]], r[at["DEF"]], r[at["SctAcc"]]]
            for r in rows])
        service.import_export(current, db=self.db, league="dev")
        service.import_export(potential, db=self.db, league="dev")
        self.first = rows[0][at["Name"]]

    def tearDown(self):
        self.folder.cleanup()

    def test_every_player_is_joined(self):
        table = service.development_outlooks(league="dev", db=self.db)
        self.assertEqual(len(table.rows), 41)
        self.assertEqual(table.notes, [])
        row = next(r for r in table.rows if r.name == self.first)
        self.assertEqual(row.traits.get("work_ethic"), "high")
        self.assertEqual(len(row.outlook.tools), 5)
        chances = [r.outlook.chance for r in table.rows]
        self.assertEqual(chances, sorted(chances, reverse=True))

    def test_one_import_alone_says_what_is_missing(self):
        other = os.path.join(self.folder.name, "other.db")
        service.import_export(BATTERS, db=other, league="dev")
        table = service.development_outlooks(league="dev", db=other)
        self.assertEqual(table.rows, [])
        self.assertIn("potential", table.notes[0])

    def test_the_command_names_a_player(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["develop", self.first, "--db", self.db,
                             "--league", "dev"])
        self.assertEqual(code, 0)
        self.assertIn("Chance to reach his potential", out.getvalue())
        self.assertIn("High work ethic", out.getvalue())


class ByHandTest(unittest.TestCase):
    def test_a_player_typed_in(self):
        out = io.StringIO()
        argv = ["develop", "Jesse Banner", "--age", f"{BANNER_AGE:.2f}",
                "--ovr", "39", "--pot", "56", "--dev-risk", "low"]
        for name, now, pot in BANNER_TOOLS:
            argv += ["--tool", f"{name}={now}/{pot}"]
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(argv), 0)
        text = out.getvalue()
        self.assertIn("Jesse Banner", text)
        self.assertIn("Avoid K", text)
        self.assertIn("Too old to fill out", text)


if __name__ == "__main__":
    unittest.main()
