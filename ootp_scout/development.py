"""Will he reach his potential? A development model for OOTP ratings.

OOTP gives every player a current and a potential rating for each tool, and
moves current toward potential as he ages. It does not say how likely he is to
get there, and the honest answer depends mostly on how many developing years
he has left.

What is documented, and what this module assumes
------------------------------------------------
OOTP does not publish its development formula. What is public:

- Under the default "development ends" target, development usually finishes
  around age 25 and aging begins around 30. A younger target moves that to
  about 23; Game Settings > Players carries both, along with development and
  aging speed multipliers (1.000 is normal).
- Community guidance from long-running OOTP leagues: improvement slows from
  about 24, players peak at 26-28, and decline takes hold around 32.
- Talent Change Randomness lets ratings and potentials jump around; with it
  turned up, busts and late bloomers both get more common.
- Work ethic and intelligence speed development; poor personalities and
  injuries slow it.

The model turns that into numbers, and every number below is an estimate
fitted to that guidance, not decoded from the game:

1. A development intensity k(age): the share of his remaining gap a player
   closes per year, falling from over 40% in his early 20s to nothing by
   28. The gap he is expected to close is 1 - exp(-integral of k from his age
   to the end).
2. Work ethic, intelligence, injury proneness and the league's development
   speed scale k; the league's development target shifts it along the age axis.
3. Where he ends up is uncertain: a normal spread around the expected peak,
   wider the more development he has left, the riskier OOTP calls him and the
   worse his scouting accuracy.
4. "Reaching" a rating means getting within half a 20-80 grade of it, because
   OOTP's 20-80 display rounds to the nearest 5 - a 57.5 shows as 60.

Everything works in 20-80 points internally, whatever scale the league uses,
so one curve serves every league.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

# --- the curve ----------------------------------------------------------------

# (age, share of the remaining gap closed per year). Linear in between, flat
# before the first point, and nothing after the last.
INTENSITY = (
    (18.0, 0.45),
    (22.0, 0.44),
    (23.0, 0.40),
    (24.0, 0.32),
    (25.0, 0.21),
    (26.0, 0.11),
    (27.0, 0.04),
    (28.0, 0.00),
)
END_AGE = INTENSITY[-1][0]

# The league's "development ends" target, as a shift along the age axis.
TARGETS = {"younger": -2.0, "default": 0.0, "older": 2.0}

# How far, in 20-80 points, he may fall short and still show his potential.
REACH_TOLERANCE = 2.5

# Spread of where he ends up, in 20-80 points: a floor for scouting noise,
# plus a part that grows with how much development he has left.
SPREAD_FLOOR = 1.5
SPREAD_PER_ROOT_YEAR = 3.5

# --- the player's other factors -----------------------------------------------

WORK_ETHIC = {"high": 1.25, "normal": 1.0, "low": 0.75}
INTELLIGENCE = {"high": 1.10, "normal": 1.0, "low": 0.90}
# Proneness slows development (time lost) and widens the outcome (a bad injury
# can take ratings away outright).
INJURY = {"iron man": (1.05, 0.95), "durable": (1.02, 0.97),
          "normal": (1.0, 1.0), "fragile": (0.90, 1.20),
          "wrecked": (0.80, 1.40)}
# OOTP's own Development Risk. Read as how uncertain the outcome is, so it
# widens or narrows the spread rather than moving the expectation.
DEV_RISK = {"low": 0.8, "medium": 1.0, "high": 1.3, "extreme": 1.6}
SCOUTING = {"very high": 0.9, "high": 1.0, "average": 1.15, "low": 1.35}

# Column headers OOTP (or a custom view) may carry for each factor.
TRAIT_COLUMNS = {
    "work_ethic": ("WE", "Work Ethic", "WRK", "W.E."),
    "intelligence": ("INT", "Intelligence", "IQ"),
    "injury": ("Prone", "Injury Prone", "Inj Prone", "Injury Proneness",
               "INJ"),
    "dev_risk": ("Dev Risk", "DevRisk", "Development Risk", "RISK", "Risk",
                 "DEV"),
}

# Each tool, its current-ratings column and its potential column.
BATTER_TOOLS = (("Contact", "CON", "CON P"), ("Gap", "GAP", "GAP P"),
                ("Power", "POW", "POW P"), ("Eye", "EYE", "EYE P"),
                ("Avoid K", "K's", "K P"))
PITCHER_TOOLS = (("Stuff", "STU", "STU P"), ("Movement", "MOV", "MOV P"),
                 ("Control", "CON", "CON P"))

SCALE_BOUNDS = {"20 to 80": (20.0, 80.0), "1 to 100": (1.0, 100.0),
                "1 to 20": (1.0, 20.0), "1 to 10": (1.0, 10.0),
                "2 to 8": (2.0, 8.0), "1 to 5": (1.0, 5.0)}


CAVEAT = ("An estimate: OOTP does not publish its development formula, so "
          "the age curve is fitted to community guidance (growth slows from "
          "24 and ends near 25-27 under default settings). Set the league's "
          "development speed and target to match your save.")


# --- reading the factors --------------------------------------------------------

def _level(raw: str | None, table: dict) -> str | None:
    """A text or numeric trait as one of the table's keys, or None."""
    text = (raw or "").strip().lower()
    if not text or text in {"-", "?", "unknown", "n/a"}:
        return None
    for key in table:
        if text == key or text.replace("-", " ") == key:
            return key
    # OOTP abbreviates: H / N / L, Avg, V.High and the like.
    aliases = {"h": "high", "hi": "high", "n": "normal", "avg": "normal",
               "average": "normal", "l": "low", "lo": "low",
               "med": "medium", "m": "medium", "very high": "extreme",
               "v. high": "extreme", "vhigh": "extreme",
               "ironman": "iron man", "iron": "iron man"}
    if text in aliases and aliases[text] in table:
        return aliases[text]
    if "normal" in table and aliases.get(text) == "medium":
        return "normal"
    if "medium" in table and aliases.get(text) == "normal":
        return "medium"
    try:
        value = float(text)
    except ValueError:
        return None
    # A numeric personality rating: read the top and bottom fifths as high
    # and low on whatever scale it uses (1-100, 20-80 and 1-200 all centre
    # near the middle of their range).
    high = 140 if value > 100 else (65 if value > 20 else 4)
    low = 60 if value > 100 else (35 if value > 20 else 2)
    if "high" in table and value >= high:
        return "high"
    if "low" in table and value <= low:
        return "low"
    return "normal" if "normal" in table else None


def read_traits(values: dict[str, str]) -> dict[str, str]:
    """Pick whatever development factors an export row happens to carry."""
    lowered = {k.strip().lower(): v for k, v in values.items()}
    tables = {"work_ethic": WORK_ETHIC, "intelligence": INTELLIGENCE,
              "injury": INJURY, "dev_risk": DEV_RISK}
    found: dict[str, str] = {}
    for trait, headers in TRAIT_COLUMNS.items():
        for header in headers:
            raw = lowered.get(header.lower())
            level = _level(raw, tables[trait]) if raw is not None else None
            if level:
                found[trait] = level
                break
    return found


# --- the maths ------------------------------------------------------------------

def intensity(age: float, shift: float = 0.0) -> float:
    """Share of the remaining gap closed per year at this age."""
    age = age - shift
    if age <= INTENSITY[0][0]:
        return INTENSITY[0][1]
    for (a0, k0), (a1, k1) in zip(INTENSITY, INTENSITY[1:]):
        if age <= a1:
            return k0 + (k1 - k0) * (age - a0) / (a1 - a0)
    return 0.0


def development_left(age: float, *, speed: float = 1.0,
                     shift: float = 0.0, step: float = 0.05) -> float:
    """The integral of k from his age to the end of development."""
    total, a = 0.0, age
    end = END_AGE + shift
    while a < end:
        width = min(step, end - a)
        total += intensity(a + width / 2, shift) * width
        a += width
    return total * speed


def _normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def to_2080(value: float, scale: str | None) -> float:
    low, high = SCALE_BOUNDS.get((scale or "").strip(), (20.0, 80.0))
    return 20.0 + (value - low) * 60.0 / (high - low)


def from_2080(value: float, scale: str | None) -> float:
    low, high = SCALE_BOUNDS.get((scale or "").strip(), (20.0, 80.0))
    return low + (value - 20.0) * (high - low) / 60.0


@dataclass
class ToolOutlook:
    name: str
    current: float
    potential: float
    expected_peak: float
    chance: float

    @property
    def gap(self) -> float:
        return self.potential - self.current


@dataclass
class Outlook:
    """What the model expects of one player."""

    age: float
    current: float | None
    potential: float | None
    expected_peak: float | None
    chance: float | None
    share_closed: float
    years_left: float
    multiplier: float
    spread: float
    tools: list[ToolOutlook] = field(default_factory=list)
    factors: list[str] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        if self.current is None or self.potential is None:
            return "No potential to compare against"
        if self.potential - self.current <= 1:
            return "Already there"
        if self.years_left <= 0:
            return "Done developing - what you see is what you get"
        if self.chance is None:
            return ""
        if self.chance >= 0.6:
            return "Likely to reach his potential"
        if self.chance >= 0.3:
            return "A real chance to reach his potential"
        if self.chance >= 0.1:
            return "Unlikely to fill out, but has growth left"
        return "Too old to fill out - expect partial growth"


def percent(chance: float | None) -> str:
    """A chance as a reader wants it: never a flat 0% or 100%."""
    if chance is None:
        return ""
    if chance < 0.01:
        return "<1%"
    if chance > 0.99:
        return ">99%"
    return f"{chance:.0%}"


def _chance(gap: float, share: float, spread: float) -> float:
    shortfall = gap * (1.0 - share)
    return 1.0 - _normal_cdf((shortfall - REACH_TOLERANCE) / spread)


def outlook(age: float, *, current: float | None = None,
            potential: float | None = None,
            tools: list[tuple[str, float, float]] = (),
            scale: str | None = "20 to 80",
            traits: dict[str, str] | None = None,
            scouting: str | None = None,
            speed: float = 1.0, target: str = "default") -> Outlook:
    """Project how much of his gap a player closes, and his odds of all of it.

    `age` may carry a fraction: 24 years and 305 days is 24.84, and is nearly a
    year further along than a fresh 24-year-old. An export's whole-year age is
    best passed as age + 0.5. `current` and `potential` are the overall
    ratings, `tools` the (name, current, potential) of each tool, all on
    `scale`.
    """
    traits = traits or {}
    factors: list[str] = []
    multiplier = speed
    if speed != 1.0:
        factors.append(f"League development speed {speed:.3f}")
    work = traits.get("work_ethic")
    if work in WORK_ETHIC:
        multiplier *= WORK_ETHIC[work]
        if work != "normal":
            factors.append(f"{work.title()} work ethic "
                           f"(x{WORK_ETHIC[work]:.2f} development)")
    smart = traits.get("intelligence")
    if smart in INTELLIGENCE:
        multiplier *= INTELLIGENCE[smart]
        if smart != "normal":
            factors.append(f"{smart.title()} intelligence "
                           f"(x{INTELLIGENCE[smart]:.2f} development)")
    widen = 1.0
    injury = traits.get("injury")
    if injury in INJURY:
        pace, spread_by = INJURY[injury]
        multiplier *= pace
        widen *= spread_by
        if injury != "normal":
            factors.append(f"{injury.title()} injury proneness")
    risk = traits.get("dev_risk")
    if risk in DEV_RISK:
        widen *= DEV_RISK[risk]
        factors.append(f"{risk.title()} development risk "
                       f"(outcome spread x{DEV_RISK[risk]:.1f})")
    accuracy = (scouting or "").strip().lower()
    if accuracy in SCOUTING:
        widen *= SCOUTING[accuracy]
        if accuracy not in ("high", "very high"):
            factors.append(f"{accuracy.title()} scouting accuracy - his "
                           "potential itself is a guess")

    shift = TARGETS.get((target or "default").lower(), 0.0)
    left = development_left(age, speed=multiplier, shift=shift)
    share = 1.0 - math.exp(-left)
    years_left = max(0.0, END_AGE + shift - age)
    spread = (SPREAD_FLOOR + SPREAD_PER_ROOT_YEAR * math.sqrt(left)) * widen

    def peak_and_chance(now: float, ceiling: float) -> tuple[float, float]:
        now80, ceiling80 = to_2080(now, scale), to_2080(ceiling, scale)
        gap = max(0.0, ceiling80 - now80)
        expected = now80 + gap * share
        return from_2080(expected, scale), _chance(gap, share, spread)

    expected_peak = chance = None
    if current is not None and potential is not None:
        expected_peak, chance = peak_and_chance(current, potential)
    tool_outlooks = []
    for name, now, ceiling in tools:
        if now is None or ceiling is None:
            continue
        peak, odds = peak_and_chance(now, ceiling)
        tool_outlooks.append(ToolOutlook(name, now, ceiling, peak, odds))

    return Outlook(age=age, current=current, potential=potential,
                   expected_peak=expected_peak, chance=chance,
                   share_closed=share, years_left=years_left,
                   multiplier=multiplier, spread=spread,
                   tools=tool_outlooks, factors=factors)


def tools_from(role: str, current: dict[str, str], potential: dict[str, str]
               ) -> list[tuple[str, float, float]]:
    """Pair each tool's current rating with its potential."""
    def number(raw):
        try:
            return float((raw or "").strip())
        except ValueError:
            return None
    pairs = PITCHER_TOOLS if role == "pitcher" else BATTER_TOOLS
    found = []
    for name, now_column, ceiling_column in pairs:
        now = number(current.get(now_column))
        ceiling = number(potential.get(ceiling_column))
        if now is not None and ceiling is not None:
            found.append((name, now, ceiling))
    return found


def describe(player: str, view: Outlook, scale: str | None = "20 to 80"
             ) -> list[str]:
    """The outlook as lines of text, for the terminal and the player card."""
    lines = [f"{player} - age {view.age:.1f}"]
    if view.current is not None and view.potential is not None:
        lines.append(f"  Overall {view.current:.0f} now, potential "
                     f"{view.potential:.0f}; expected peak "
                     f"{view.expected_peak:.0f}")
    if view.chance is not None:
        lines.append("  Chance to reach his potential: "
                     f"{percent(view.chance)}")
    lines.append(f"  Development left: about {view.share_closed:.0%} of the "
                 f"gap closes from here ({view.years_left:.1f} developing "
                 "years remain)")
    lines.append(f"  Verdict: {view.verdict}")
    if view.tools:
        lines.append("")
        lines.append(f"  {'Tool':<10}{'Now':>6}{'Pot':>6}{'Exp peak':>10}"
                     f"{'Chance':>9}")
        for tool in view.tools:
            lines.append(f"  {tool.name:<10}{tool.current:>6.0f}"
                         f"{tool.potential:>6.0f}{tool.expected_peak:>10.1f}"
                         f"{percent(tool.chance):>9}")
    if view.factors:
        lines.append("")
        lines.extend(f"  - {factor}" for factor in view.factors)
    return lines
