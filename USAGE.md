# Using ootp-scout

Operational detail. See [README.md](README.md) for what the project is
and why it is built the way it is.

## The window

Double-click **`OOTP-Scout.exe`** (or **`OOTP-Scout.bat`** in a checkout, or
run `python -m ootp_scout` with nothing after it) and the window opens.

**Importing is one click.** In OOTP, switch a player list to a ratings view
and use **Report → Write report to disk**, then press **Import newest OOTP
report**. **Import a file…** picks one by hand instead. Two boxes beside the
buttons are ticked by default:

- **Overwrite previous import** - the new list replaces the last one of the
  same league and ratings view (batting or pitching, current or potential),
  and the database file is compacted so it does not grow. Untick it to keep a
  history across imports instead.
- **Delete old OOTP reports** - OOTP leaves a new timestamped HTML file in the
  save's `news/html/temp` folder every time you write a report, and never
  cleans them up. Once one is imported, the older ones there are deleted. Only
  files OOTP named itself, in that folder, and older than the one imported.

The window then opens on the projections:

| Tab | Columns |
| --- | --- |
| **Hitting projections** | PA, AVG, OBP, SLG, HR, SB, wOBA, wRC+, Bat, BsR, Fld, PosAdj, Def, WAR, wRC+ vL, wRC+ vR, WAR splits |
| **Pitching projections** | G, GS, IP, ERA, FIP, WHIP, K/9, BB/9, HR/9, K%, BB%, WAR, WAR/200, ERA vL, ERA vR, WAR splits |
| **Underrated** | The ranking against the scouting grade, described below |

After Grade come the same comparison the Underrated tab makes, so each
projection is read against the player's overall rating: **Implied** (the
grade his projected WAR is worth), **+/-** (that minus the grade he has),
**Exp WAR** (what his grade would predict), **Diff** (his WAR minus that) and
**z** (how unusual the gap is). Rows are tinted green when he projects well
above his rating and red when well below, matching the Underrated tab. Sort by
Diff to see who most outplays his OVR. The comparison needs at least five
players to fit against, so a smaller list shows the projections alone.

Every column sorts, best first by WAR to start with; double-click a player for
his full projected season. The projections need no fit, so they work for a
list of three as well as three hundred.

**Fielding.** Bat, BsR, Fld and PosAdj are WAR's own terms, in runs over the
season: hitting, baserunning, the glove, and the positional adjustment for
where he plays. Def is Fld plus PosAdj, as FanGraphs writes it, and WAR is
those four divided by ten plus a replacement allowance for playing time. Fld
comes from the single **DEF** rating the ratings views carry, so it measures
how good a defender he is, not how well he suits one position over another.
A player exported without a DEF rating shows Fld and Def blank rather than
zero, because the model then charges nothing for his glove at all.

**Fielding at every position.** OOTP rates every player at every position
(C, 1B, 2B, 3B, SS, LF, CF, RF) on the same scale as his other ratings. Give
the tool those ratings and each one goes through the same zone-rating formula
DEF does, with that position's adjustment, so the card shows Fld, Def and WAR
at every position he can play, best first. The hitting tab adds **Best pos**
and **WAR there**. Two ways to get them in:

- **Fielding Ratings report.** Switch the same player list to OOTP's Fielding
  Ratings view, write the report, and import it after the batting one. It
  carries no hitting ratings, so it is matched to the hitters already stored
  by name and only adds the positions. A later batting import keeps them.
- **A custom batting view** with the eight position columns added. One report
  then does both.

A position rated blank or 0 means he cannot play there and is left out. Only
the glove and the positional adjustment change between positions; the bat,
legs and playing time are the same wherever he stands.

**Splits.** The current-ratings views carry split ratings: CON and POW
against left- and right-handed pitching for hitters, STU against left- and
right-handed batters for pitchers. Each player is projected twice more, once
from each side's ratings with everything else unchanged, which gives the vL
and vR columns. **WAR splits** blends the two by how much of a season falls on
each side: a hitter faces a lefty in about 27% of his plate appearances, and a
right-handed pitcher faces about 44% left-handed batters, a left-hander about
30% (switch hitters turn around). The player card also shows OPS, FIP, K% and
WAR on each side.

WAR itself stays the calculator's number, projected from the overall ratings,
so it still matches the site. When OOTP's overall rating is a fair average of
the splits, WAR and WAR splits agree; where they part, that is a platoon
player, and WAR splits is the better guide to an everyday role. The potential
views carry no split ratings, so those columns are blank there.

The **Underrated** tab is the original table: the whole pool, sortable and
tinted the same way the spreadsheet is. The toolbar also covers tagging,
player history, trades and exporting a sheet.

### The filters

| Control | What it does |
| --- | --- |
| **League** | Which league. Never combined, because their scales differ. |
| **Team** | One club. Narrows who is **listed**, not who they are measured against - see below. |
| **Ratings** | Current (OVR) or potential (POT). |
| **Role** | Batters or pitchers. |
| **Group** | One tagged batch - a draft class, a free agent list, a Rule 5 pool. |
| **Seen** | How recently a player has to have been seen to still count. |
| **Ignore below** | Drop players graded under this before fitting. |
| **Find** | Hides rows whose name does not match. No refit, so it is instant. |

Double-click a row for that player's full projected season — see below.

### Stats on the table itself

The columns after the analysis are projected stats, and which ones appear
follows the **Role** filter, because the two roles share almost nothing worth
a column — an ERA says nothing about a hitter.

| Role | Columns |
| --- | --- |
| batter | PA, HR, AVG, OBP, SLG, ISO, wOBA, wRC+, BB%, K% |
| pitcher | GS, IP, ERA, FIP, WHIP, HR/9, K%, BB%, WAR/200, rWAR |
| all | PA, IP, wRC+, ERA, WAR/200 — the few that read side by side |

The table scrolls sideways; the player card (double-click) has the rest,
including K/9, BB/9, K/BB, BABIP, ERA+ and the counting stats.

### Is his WAR innings or effectiveness?

WAR is exactly linear in innings in this model, so dividing it out separates
the two. **WAR/200** is what he would be worth over 200 innings — the rate —
and **IP** is how much of him there is.

```
                 IP     ERA      K%     BB%    HR/9     WAR   WAR/200
workhorse SP  189.6    2.98    29.4     6.5    0.77    6.48      6.83
short SP      157.5    2.98    29.4     6.5    0.77    5.18      6.57
reliever       85.3    2.98    29.4     6.5    0.77    1.98      4.63
```

Three pitchers with identical rate stats and WAR from 6.48 to 1.98. All of
that gap is workload. Sort by WAR to find who helps most this season; sort by
WAR/200 to find who is actually best. (The reliever's lower WAR/200 is not an
error: relief innings carry a higher replacement level, so the same rate is
worth less.)

**K% and BB% are per batter faced**, not per nine, because per nine confounds
a pitcher's rate with how deep he goes into games. K/9 and BB/9 are still on
the card.

Every one of them sorts, and a cell that does not apply to a player's role is
left blank rather than zeroed: an ERA of 0.00 for a left fielder would read as
a projection. Sorting on a stat puts the blanks last in **both** directions,
so reversing an ERA sort does not march every hitter to the top.

Rows imported before a stat existed show it blank too, rather than guessing.
wOBA needs hit-by-pitches and K%/BB% need batters faced; neither was stored
until now, so both stay empty on older rows until you import that view again.

### wOBA and wRC+

wOBA weights each way of reaching base by the runs it actually produces,
rather than by how it moves on-base and slugging. The linear weights are the
one thing here taken from outside — deriving them needs a run-expectancy
matrix that an OOTP export does not carry — but **the scale is derived**, from
wOBA's own definition: it is whatever makes the league's wOBA equal its OBP,
using the same league totals the projection model is built on.

That derivation reproduces the published wOBA weights to within 2.2%, and
uniformly, so the *shape* matches exactly and the offset is scale alone (the
denominator here omits sacrifice flies, which an export does not carry).

```
                derived   published
  walks           0.705       0.690
  singles         0.889       0.870
  doubles         1.244       1.217
  home runs       1.982       1.940
```

**That 2.2% cancels out of wRC+ entirely**, because wRC+ divides by the same
scale it multiplied by. Only the displayed wOBA carries it.

An earlier version of this tool argued wRC+ was just OPS+ renamed. That was
true of the *shortcut* — deriving runs from OPS+, which is what the projection
model does internally for WAR. Computed properly from wOBA it is a different
number: on a real pool the two run 5-10 points apart, because OPS+ treats a
walk and a single by their effect on two rate stats while wRC+ treats them by
their run value. The column is wRC+.

One consequence worth knowing: WAR still comes from the model's OPS+-derived
run estimate, so a player's wRC+ and his WAR are not computed from the same
offensive number. They will usually agree and occasionally will not.

**Team does not narrow the fit.** Picking your club lists your 35 players but
still measures them against all 596 in the league, and keeps the rank each one
holds league-wide. Ranking a club against its own roster would answer a
different question - who is best on this team - and 35 players is too few to
fit anything on. (`report --team` on the command line does fit inside the club,
and says so; the window deliberately does not.)

**Seen is how you drop players you no longer have.** Every import is kept, so a
player's last sighting is still his latest one - which means someone traded
away keeps appearing on the team he was last seen playing for, forever. Set
Seen to **newest import** and only players in your most recent export are
listed. The window says how many it hid, and when Seen is "any time" it warns
how many rows are older than the newest import.

Nothing needs to be installed to run it — no Python, no libraries. Windows will
warn the first time, because the file is not code-signed: **More info →
Run anyway**.

From a checkout, the same window opens with:

```bash
python -m ootp_scout gui
```

Everything below is the terminal equivalent, and does more: the window covers
the common loop, the commands cover all of it.


## A player's projected season

Double-click any row (or press Enter on it) and you get the full projection
behind that row's WAR — the evidence, rather than the conclusion.

For a hitter: G, PA, AB, H, 2B, 3B, HR, BB, SO, SB, CS, AVG, OBP, SLG, OPS,
ISO, BABIP, BB%, K%, OPS+. For a pitcher: G, GS, IP, H, HR, ER, BB, SO, ERA,
FIP, WHIP, K/9, BB/9, HR/9, K/BB, BABIP, ERA+.

```
GF EXGB
SP  age 25
OVR 60  implied 71  (+11)
WAR 6.86   expected 6.77   z +1.34
rWAR 6.57

PROJECTED SEASON
      G     GS     IP      H     HR     ER
     30     30  185.6    147     15     59

     BB     SO    ERA    FIP   WHIP    K/9
     44    224   2.85   2.59   1.03   10.9

   BB/9   HR/9   K/BB  BABIP   ERA+    WAR
    2.1    0.7   5.09   .292    146    6.9
```

The ratios — ISO, BB%, K%, K/9, BB/9, HR/9, K/BB — are derived on display from
the counting stats, not stored. A stored ratio is a second copy of the same
fact, free to drift from the first.

`lookup` prints the same line, and **the spreadsheet carries every stat as its
own column**, so you can sort by projected ERA or filter on K/9 across a whole
league. In a sheet holding both roles the pitching columns that would collide
are marked — `H` is hits, `H (P)` is hits allowed.

**Lines are only stored from the import that recorded them.** Players already
in your database from before this existed show "Not recorded" on the card until
you re-import that export. Nothing else about them is affected.


## Workflow

In OOTP: pick your player list, switch to one of the ratings views below, then
**Report → Write report to disk**. OOTP does not prompt for a location — it
writes a timestamped file into the save's own folder and opens it in your
browser, which you can ignore. So just ask for the newest one:

```bash
python -m ootp_scout flag latest
```

That is the whole loop. It reads OOTP's HTML directly, works out the rating
scale, projects every player, ranks them by residual and records the lot in the
database. No browser, no clipboard, no download.

Or double-click **`OOTP-Scout-Menu.bat`**, which walks through it and returns
to a menu afterwards rather than closing (**`OOTP-Scout.bat`** opens the
window instead):

```
  ADD TO THE DATABASE
    [1]  Scout           export -> database, no browser needed
    [T]  Scout + tag     same, labelled (a draft class, say)
    [2]  Prepare only    copy a paste block for ootpcalculator.com
    [3]  Record only     you have already downloaded the CSV

  USE THE DATABASE
    [4]  Look up a player
    [5]  League report   spreadsheet of one league
    [6]  Prospect report same, graded against POT
    [7]  What is stored
    [8]  List leagues
    [9]  Test a trade

    [W]  Open the window
```

Recording a pool does not write a spreadsheet. Everything accumulates in the
database, and options 5 and 6 build a sheet from it when you want one.

### Using the site instead

The projection maths is a port of [ootpcalculator.com](https://ootpcalculator.com),
so the site is no longer needed — but it stays supported, in case you would
rather see its own numbers or the port falls behind a game update.

```bash
python -m ootp_scout prepare --latest
```

puts the paste block **on your clipboard**. Then:

1. Open the [batter](https://ootpcalculator.com/batter-projections) or
   [pitcher](https://ootpcalculator.com/pitcher-projections) projections page
2. Set **RATINGS SCALE** to the scale `prepare` reported, then click **BATCH INPUT**
3. **Ctrl+V**, click **SUBMIT**
4. Click **DOWNLOAD CSV**

```bash
python -m ootp_scout flag latest latest --out targets.xlsx
```

The first `latest` is the newest report, the second is the newest
`*-projections*.csv` in your Downloads. A path works anywhere `latest` does.
If the two do not correspond, `flag` says so rather than ranking the handful
of names that happened to overlap.

HTML, TSV and CSV are all accepted wherever a report is expected, so if you
prefer to select the table in the browser and copy it yourself, paste it into a
`.tsv` and pass that instead. `--no-copy` skips the clipboard step.

## Output

```
View: Batting Ratings   Grade column: OVR   Matched: 41 of 41 players
  fit[hitters] n=41 slope=+0.2201 WAR per grade point, residual sd=1.64
    position offsets vs C: CF +2.24, SS +1.51, 3B +0.69, 2B -0.41, RF -0.60, 1B -0.89

MOST UNDERRATED - projecting above what their grade implies
  #  Player                   Pos  Age   OVR  Impl   +/-    WAR    Exp   Diff     z  Scouting
---------------------------------------------------------------------------------------------
  1  Sleeper Sam              CF    20    35    72   +37   7.30  -0.75  +8.05  4.92  Low
  2  Player 00                RF    28    55    62    +7   2.30   0.82  +1.48  0.91  High
  3  Player 26                C     21    55    60    +5   2.60   1.41  +1.19  0.73  High
```

Name the output `.xlsx` and you get a formatted spreadsheet instead of a CSV.
It holds **every player in the pool**, best differential first, with each
player's tool ratings alongside the analysis columns — so it doubles as a
scouting sheet you can filter and sort. Rows are tinted in both directions:

| Colour | Meaning |
| --- | --- |
| Green | Underrated, z ≥ 2.0 |
| Amber | Underrated, z ≥ 1.0 |
| Peach | Overrated, z ≤ −1.0 |
| Red | Overrated, z ≤ −2.0 |
| None | Within a standard deviation — grade and projection agree |

`--limit` only trims the tables printed to the terminal; the sheet always keeps
everyone, because the uncoloured middle is what makes the highlighted extremes
legible. `--highlight-z` moves the strong threshold. A second sheet records the
fitted line, the position offsets and the thresholds, so the numbers can be
argued with rather than just trusted. Writing `.xlsx` needs `openpyxl`; a `.csv`
name stays dependency-free.


## Will he reach his potential?

The **Development** tab puts each player's current overall beside his
potential and estimates his chance of getting there. It needs two imports of
the same list: the ratings view and its **(Potential)** view. Players are
matched by name, and anyone in only one of them is left out.

| Column | Meaning |
| --- | --- |
| **OVR / POT / Gap** | Where he is, where the scout thinks he can get, and the distance |
| **Exp peak** | The overall he is expected to top out at |
| **Chance** | The chance he gets within half a grade of his potential |
| **Closes** | The share of his gap the model expects him to close from here |
| **WE, INT, Prone, Dev risk** | Work ethic, intelligence, injury proneness and OOTP's development risk, when the view carries them |

Double-click a player for each tool on its own (Contact, Gap, Power, Eye,
Avoid K for hitters; Stuff, Movement, Control for pitchers). **Check a player
by hand…** answers for anyone without an import: type his age (years and
days), overall, potential, any tools, and his personality.

From the command line:

```bash
python -m ootp_scout develop                    # the league, best chance first
python -m ootp_scout develop "Jesse Banner"     # one stored player
python -m ootp_scout develop "Banner" --age 24.84 --ovr 39 --pot 56 \
    --tool Contact=45/60 --tool "Avoid K=40/65" --dev-risk low
```

**How it works.** OOTP doesn't publish its development formula, so this is
an estimate built from what is public. Under the default settings,
development usually ends around 25 and aging starts around 30. Leagues that
have run for years report that improvement slows from about 24 and players
peak at 26-28. The model gives each age a share of the remaining gap that a
player closes per year: over 40% in his early 20s, about 30% at 24, 20% at
25, 10% at 26, and nothing from 28. Where he ends up is spread around that
expectation. The spread is wider the more development he has left, the higher
OOTP rates his development risk, and the worse his scouting accuracy.
High work ethic speeds development (x1.25), as does high intelligence (x1.1).
Low ratings slow it, and fragile players develop more slowly with a wider
spread.

**Match it to your save.** Game Settings > Players carries a development
speed and a "development ends" target. Set the same values on the
Development tab, or pass `--speed` and `--target` (`younger`, `default` or
`older`). Moving the target to older adds about two years of growth to
everyone.

**Personality columns.** The four ratings views don't carry personality.
Add Work Ethic, Intelligence and Injury Proneness to a custom view (headers
`WE`, `INT`, `Prone`), and the tool reads them on import. Without them,
everyone is treated as normal.

**What it is not.** OOTP's potentials move as well. Talent Change Randomness
can raise or lower them, and a player who stops developing usually has his
potential cut to meet his current ratings. So "won't reach it" usually ends
with his POT falling, not with him playing below it for years.

## Projected standings

```bash
python -m ootp_scout standings
python -m ootp_scout standings --team "Cubs"     # that team's depth chart
python -m ootp_scout standings --games 100       # a shorter season
```

Or press **Standings** in the window.

```
   #  Team                        W    L     WAR  Batting  Pitching
   1  Chicago Cubs               91   71    46.0     22.1      23.9
   2  Colorado Rockies           91   71    46.0     25.4      20.5
  ...
  30  St. Louis Cardinals        67   95    22.6     11.7      10.9
```

### Why it is not a sum

Summing a team's projected WAR does not work, and the reason shapes the whole
thing. **Every player is projected as a full-season major leaguer.** An
organisation's export runs to 120-odd players, most of them in the minors, and
charging a Low-A arm for 200 major-league innings produces team totals around
**-300 WAR**. The numbers are not wrong; the question being asked of them is.

So a roster is built instead: one player per lineup slot, five starters, eight
relievers, five on the bench, with each one's WAR scaled to the playing time
that slot carries. The budgets are derived, not chosen - plate appearances from
the same league totals the projection model uses (6,014 per team over 162
games), innings from the arithmetic of a nine-inning game (1,458).

### Where the win totals come from

Team WAR plus a replacement baseline, and the baseline is derived too. Every
game has a winner, so a league's wins must total games x teams / 2. That pins
it exactly - on a 30-team league it comes out around **45 wins**, against the
~47 that real-world work puts it at. No constant is written down anywhere, and
the printed table's win column really does add up to 2,430.

### What it cannot know

**Who is actually on the roster.** Nothing in the export says so, so the best
player at each position is assumed to play - which on a deep farm system can
mean a 19-year-old catcher in A-ball. `--team NAME` prints the whole depth
chart for exactly this reason: the assumption most likely to be wrong should
be the easiest to check.

It also assumes every team stays healthy and fields its best roster all year,
which compresses the spread. Real standings run wider than these; treat the
order as the claim, not the exact records.

Unfilled slots count as replacement level - nothing above it, which is nothing
at all rather than a penalty. Free agents and the draft pool carry no team and
are left off every roster.

## The database

Every `flag` run records what it saw into `ootp_scout.db` (SQLite, standard
library, gitignored). Over a save this accumulates into a reference you can
consult instead of regenerating a spreadsheet each time.

```bash
python -m ootp_scout lookup "Sleeper Sam"     # one player, with his history
python -m ootp_scout report --out league.xlsx # rank everything held
python -m ootp_scout stats                    # what is in there
```

```bash
python -m ootp_scout report --team louisville    # one organisation
python -m ootp_scout report --role pitcher       # arms only
```

`--team` matches partially and ignores case, so `louisville` finds whatever
OOTP actually writes. It needs an organisation column in your export — add
`ORG` or `TM` to the view and it is picked up automatically; `stats` lists the
organisations held. Fitting inside one organisation says so, because a
fourteen-player baseline is far noisier than a league-wide one and the
resulting numbers are not comparable with a full-league run.

`lookup` takes a partial name and lists candidates if more than one matches.
When a player has been seen more than once it shows how his grade and
projection moved between the first look and the latest — in a save played over
seasons, that movement is the part no single snapshot can give you.

**What is stored is observations, not rankings.** A residual is measured
against whoever else was in that run, so a +2.0 inside a 41-player draft class
and a +2.0 across 800 league players are not the same claim. Storing both in
one table would invite comparing them. Instead the database keeps the raw facts
— grade, projected WAR, ratings, age, on a date — and `report` refits across
whatever you ask for. Query the whole league and you get a league-wide fit;
`--role pitcher` fits only arms.

Re-running the same export on the same day corrects that day's record rather
than piling up duplicates; a run on a later date is a genuinely new
observation. `--no-save` skips recording entirely.


## Testing a trade

```bash
python -m ootp_scout compare "Sleeper Sam, Player 15" "Player 02, Player 28"
```

Names are comma-separated, partial names resolve, and an ambiguous one is
refused rather than guessed. Both sides are measured against the same fit:

```
Projected WAR      +5.50 in your favour
Versus the grades  -2.13 wins
  You are giving up the players the grades underrate more - cheap by the
  opponent's pricing, but the ones worth keeping.
```

Two numbers because they answer different questions. **Projected WAR** is who
gets more production. **Versus the grades** is the arbitrage: an opponent
pricing by OVR — as the in-game trade value does — will happily give up players
whose projection beats their grade, and overcharge for the reverse. Winning the
first and losing the second means you took the deal the other side wanted.

**This is production, not surplus value.** No salaries or contract lengths are
recorded, so a cheap 23-year-old and an expensive 34-year-old with the same
projection look identical. Adding the contract columns to your OOTP view is
what closes that gap.


## Unusable players will wreck the fit

Exporting a whole league includes hundreds of players who would never take the
field. They are not outliers to be shrugged off - they are most of the pool,
and they set the slope.

The relationship between grade and WAR is not one straight line across the full
range. On real data, including everyone made the fitted slope 0.38 WAR per
grade point; fitting only players graded 40 and up made it 0.20. That
difference compresses the top: a six-WAR hitter read an implied **60** with no
floor and **78** with one.

```bash
python -m ootp_scout report --min-grade 40
```

The tool warns on its own when more than a third of a pool projects below
replacement. A quadratic fit does not rescue it - on real data the curve peaks
around grade 68 and turns downward, claiming a 75 is worse than a 65, and
cannot be inverted at all above its maximum.

`--min-grade` applies to the grade being fitted. A prospect graded 25 now with
a potential of 65 is therefore excluded from a *current* report — which is
right, because he would never take the field this season and including him
recreates the distortion. `--min-any-grade` keeps such players when you want
them.

Pick the floor by where your league's players actually stop being usable, and
keep it the same between runs - changing it changes every number.

## Why high-graded players were all showing red

A straight line through grade and WAR is wrong in a measurable way: the real
relationship is concave, so a line over-predicts at the top. On real league
data, mean residual by grade under a linear fit ran

```
OVR 45  +0.29      OVR 60  -0.25
OVR 50  +0.26      OVR 65  -0.71
```

Every player above 60 was marked overrated by the shape of the model, not by
anything about the player. The baseline is therefore fitted as a **monotone
curve** through binned means rather than a straight line — it follows the shape
in the data while never going down, which keeps the implied grade invertible.
That took the bias at OVR 65 from -0.71 to -0.05.

`--shape linear` restores the old behaviour. Raising `--degree` does not help
and should not be used for this: a quadratic on the same data peaks near grade
68 and turns downward, claiming a 75 is worse than a 65.

## Implied grades that make no sense

Two ways this went wrong, both now handled.

**Absurd highs.** The curve is inverted to get an implied grade, and inverting
past its top end divides by the slope of the last segment. Real pitcher data
had a top bin rising 0.06 WAR across five grade points, so a 5.66-WAR arm came
out at an implied **227**. Extrapolation now uses a slope held to at least half
the curve's overall rise, and the result is clamped to what the rating scale
can actually express — 20-80 or 1-100, taken from the league itself. Armando
Nunez went from 227 to 80.

Batters were unaffected because their top segment rises healthily; this was a
pitcher problem, which is why it looked like pitchers were "weird".

**Absurd lows.** Same mechanism at the bottom, same fix. Nothing reads below
the scale's floor now.

**Pitchers in the batting pool.** OOTP puts pitchers in a Batting Ratings
export with their hitting ratings and their *pitching* grade. Measuring a
pitcher's bat against a grade that describes his arm is a category error, and a
loud one — a starter led the overrated list because of it. Players whose
position belongs to the other role are dropped from the fit and reported.

## Implied grade is within a role, not across them

A pitcher and a hitter with the same projected WAR will not show the same
implied grade, and should not. Each is measured against his own group's curve,
because a grade of 70 does not mean the same number of wins for a starter, a
reliever and a shortstop — which is equally true of OOTP's own OVR.

**Use WAR to compare across roles. Use the implied grade and the differential
to compare within one.**

Starters and relievers are fitted apart from each other for the same reason,
and it matters more than it sounds. On real league data the gap between them
ran 0.54 wins at grade 40 and 4.22 at grade 70 — a starter's innings scale with
his quality and a reliever's do not. A position offset is a constant and cannot
express a gap that widens, so forcing one curve through both flattened its top,
and every good pitcher fell off the end of the scale. Split apart, the starter
curve reaches 4.94 WAR where the blended one stopped at 2.50.

`--no-split-starters` puts them back together if you want to see it.

## Groups: a draft class, a free agent list, a Rule 5 pool

A **group** is a labelled import. It is how you look at one pool of players
without the rest of the league in front of you.

In the window: type the label into the **Tag** box on the toolbar *before* you
import, then pick it from **Group** afterwards. On the command line:

```bash
python -m ootp_scout flag latest --tag "2033 draft"
python -m ootp_scout report --tag "2033 draft" --out draft2033.xlsx
```

The label is whatever you want — `2033 draft`, `FA class`, `rule 5`,
`waiver wire`. One export per group: in OOTP, open that list (the draft pool,
the free agent list, the Rule 5 eligibles), switch to a ratings view, write the
report, then import it with the label typed in.

`stats` lists the groups held, and the window's Group picker shows each with
how many players it holds.


## Replacing an import instead of adding to it

In the window this is **Overwrite previous import**, ticked by default. On the
command line, pass `--replace`:

```bash
python -m ootp_scout flag latest --replace
```

The new rows go in first; only then are this league's **earlier imports of the
same ratings view** deleted - everything older than the import just written,
including an earlier list from the same day - and the database is compacted so
the file actually shrinks. That ordering matters — deleting first would
leave nothing at all behind if the import then failed.

The scope is deliberately narrow. Replacing a batting import does not touch
the pitchers, and replacing current ratings does not touch potential: they
arrive as separate exports, so one being refreshed says nothing about the
others. Other leagues are never touched.

**It deletes history.** Players who have left stop appearing, which is the
point — but `lookup` can no longer show anyone's grade or WAR over time in
that view, because the earlier observations are gone. If all you want is to
stop seeing players you no longer have, the **Seen** filter does that without
deleting anything. Untick the box in the window to keep history.

**The fit still uses the whole league.** That is the point, and it is not a
detail: a draft class measured against itself only tells you who is the best of
a bad bunch. Measured against the league they are joining, an OVR 35 teenager
whose projection implies a 63 is visible as what he is. The report says which
it did:

```
Database report: Top Shelf - 54 players, current ratings, refitted together
  showing 13 tagged '2033 draft', measured against all 54
```

`--fit-on-tag` restricts the fit as well, if you really do want a
within-class ranking.

Tags are scoped to a league, so the same label can be reused across saves.

## Multiple leagues

If you play in several online leagues, each is kept separate:

```bash
python -m ootp_scout leagues                        # what is held
python -m ootp_scout report --league "Sim Nation"   # one league
python -m ootp_scout forget "Old League"            # remove one
```

The league is taken from the save the report came out of — OOTP writes reports
inside `saved_games/<save>.lg/`, so it identifies itself and you need not say.
`--league` overrides when a report has been moved somewhere else.

**Leagues are never combined, and `report` refuses to guess between them.**
Each has its own talent pool and run environment, and they may run different
rating scales — a 55 on 20-80 is not a 55 on 1-100. A fit spanning both would
be meaningless, and the output would look perfectly normal, so the tool asks
rather than picking. With a single league in the database no flag is needed.

The scale is recorded per league, and `leagues` shows it. `forget` deletes a
league and everything recorded for it; it asks you to type the name to confirm,
or takes `--yes`.


## rWAR, for pitchers

The calculator reports one WAR for pitchers, sitting next to FIP — so it is the
fielding-independent kind, built from strikeouts, walks and home runs. Its
output also carries **IP** and **R**, which is everything a runs-allowed WAR
needs, so pitcher runs show an **rWAR** column and the **rWAR − WAR** gap
beside it.

Where they disagree is the point. A pitcher whose rWAR trails his WAR gave up
more runs than his peripherals imply — usually his BABIP or home-run rate doing
the damage rather than his strikeout and walk skills. In the fixture pool, Ace
Sleeper projects 9.10 WAR but 7.80 rWAR.

Runs-above-replacement needs a replacement baseline, which the calculator does
not expose. Rather than import a number from a different run environment, the
baseline is solved so the pool's mean rWAR equals its mean WAR. The two columns
then sit on one scale by construction and the per-pitcher gap is not
contaminated by a level shift. **This is pool-relative and is not
Baseball-Reference's rWAR** — do not quote it as one.

The columns appear only when the projections carry innings, so batter runs are
unaffected.


## The implied grade

Beside each player's actual grade sits the grade his projection *implies* —
the same fitted line read backwards. Instead of "this player is +8.05 wins
above expectation", it says **OVR 35, implied 72**, which is the gap stated in
the units the grade is written in.

```
  #  Player                   Pos  Age   OVR  Impl   +/-    WAR    Exp   Diff     z  Scouting
  1  Sleeper Sam              CF    20    35    72   +37   7.30  -0.75  +8.05  4.92  Low
```

It undoes the position offset too, so two players with the same WAR at
different positions imply different grades — exactly as they should.

Two caveats. It can land outside the rating scale: a dreadful projection on a
20-80 save can imply a grade below 20, because the line keeps going where the
scale stops. And it is blank when the fit has no grade term at all (a pool where
every grade is identical), since then every grade implies the same WAR and the
question has no answer.


## Both ends of the ranking

Both ends of the ranking are printed. **Most underrated** are the players to
target; **most overrated** are the same fit read downwards — players projecting
below what their grade implies, which is who to trade away or stop paying up
for. `--overrated N` sets how many appear in the terminal (default 10; `0`
turns it off). The spreadsheet shows both ends by colour on one sheet.

Useful flags on `flag`: `--limit`, `--min-z 1.5`, `--degree 2` (fit a curve),
`--pool` (fit hitters and pitchers together), `--no-position`.


## Getting the export out of OOTP

In OOTP, find the players you want, switch to one of these four views, then
**Report → Write report to disk**. The calculator accepts exactly these column
sets and nothing else:

| View | Grade | Ratings |
| --- | --- | --- |
| Batting Ratings | OVR | CON, GAP, POW, EYE, K's, CON/POW vL/vR, BUN, BFH, SPE, STE, DEF |
| Batting Ratings (potential) | POT | CON P, GAP P, POW P, EYE P, K P, SPE, STE, RUN, DEF |
| Pitching Ratings | OVR | STU, MOV, CON, STU vL/vR, VELO, STM, G/F, HLD |
| Pitching Ratings (potential) | POT | STU P, MOV P, CON P, VELO, STM, G/F, HLD |

All four also want `POS, #, Name, Inf, Age, B, T, SctAcc`, and optionally
`BABIP`/`SR` for batters or `HRA`/`BABIP` for pitchers. Extra columns and the
sort-arrow glyph on the sorted column are tolerated.

The **default draft-pool view will not work** — it exports OVR and POT and no
underlying ratings, so there is nothing to project from. `prepare` says so and
names the view you want instead.

### Custom views, and pages that will not take a view

Some OOTP pages (the organization view among them) have a fixed layout and will
not let you pick a ratings view. Use a page that does — a player list filtered
to the organization, minors included — and build a **custom view** with the
columns above. Extra columns are tolerated, so one custom view can hold
everything you like.

If a custom view carries current *and* potential ratings, both definitions match
and the tool says so, defaulting to current:

```
NOTE: this export carries both current and potential ratings. Using current - pass --mode to choose the other.
```

`--mode potential` (or `--mode current`) picks. That means one export can feed
both analyses: run `prepare`/`flag` once per mode, pasting each into the
calculator separately.

### Rating scales

The scale is detected from the ratings themselves and printed — match the
site's RATINGS SCALE dropdown to what it says. `--scale` overrides it.

The tell is arithmetic: OOTP's 20-80 display rounds to the nearest grade, so
every rating lands on a multiple of 5, while a 1-100 export produces off-grid
values almost immediately.

**Ratings above the top of the scale are normal and are accepted.** OOTP shows
a 90 Stealing on the 20-80 scale, and 1-100 leagues show ratings past 100. The
ceiling is not the scale's name but the calculator's own limit — 250 on its
internal scale — which works out to **95 for 20-80 and 124.75 for 1-100**.
Both are derived rather than written down, so neither can drift from the maths
that produced them. A 1-100 league that displays a 113 imports normally; only
something past 124.75 is refused, and the refusal says what the limit is.

If you have a choice, 1-100 carries more resolution than 20-80 and makes the
residual ranking finer — a 20-80 pool puts many players on identical grades,
which flattens the fit. It is a marginal gain, not a reason to change a save
you are happy with.


## How the flagging works

Ranking by projected WAR would just re-list the players you already know are
good. Instead the tool fits projected WAR against the grade across the whole
pool, then ranks by **residual** — how far a player sits above the WAR his grade
predicts.

Two things are held constant while measuring that gap:

- **Role** — hitters and pitchers are fit separately; their WAR distributions
  differ enough that pooling them leaks one group's shape into the other's
  residuals. `--pool` overrides.
- **Position** — each position gets its own intercept shift, so a catcher is
  measured against catchers. Positions share one slope, which is what makes
  this survive thin positions: fitting DH separately on four players would be
  noise, but a DH offset on a shared slope is one well-supported number. A
  position needs at least 4 players to earn an offset; below that the player is
  measured against the group's reference position. `--no-position` overrides.

The fitted offsets are printed each run and recorded in the spreadsheet, so you
can see what the adjustment actually did.

`z_score` is the residual in standard deviations, so it is comparable across
runs and across pools of different sizes. If the grade is constant across a
group (a draft pool where everyone's POT is 80), the fit falls back to the group
mean and every row is annotated saying so.

**Scouting accuracy is reported, never filtered on.** Every flagged player
carries his `SctAcc` into the output, so a hit off a Low-accuracy report is
visible as one and you can discount it yourself.


## Things that will bite you

- **`CON` means Contact in the batter views and Control in the pitcher views.**
  The column name alone is ambiguous, which is why parsing is view-based rather
  than column-based.
- **The calculator's CSV is not quoted.** It joins fields with commas, so a
  player whose name contains a comma splits into an extra column. `flag` reports
  those rows by line number instead of dropping them silently.
- **Joins are by name.** Duplicate names are dropped and reported rather than
  resolved by guessing.
- The calculator states it is tuned for 2026 MLB saves; a very different league
  environment will shift the WAR scale. That mostly cancels out in the residual,
  since every player is measured against the same fitted line.
