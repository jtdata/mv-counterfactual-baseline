# What did the aluminum shutdown actually save?

A measurement and verification study that estimates avoided energy use from a
known intervention, then measures how much of the answer comes from the
estimator and how much from decisions made before any estimator runs.

> **Status:** complete. All seven notebooks are written and run. The design
> was pre-registered in
> [ADR-0002](docs/adr/0002-treatment-year-and-anticipation.md) through
> [ADR-0005](docs/adr/0005-predictor-set-for-the-synthetic-control.md) before
> any estimate existed, and the results below include the places where the
> pre-registration turned out to be wrong. Every number here is produced by a
> notebook in this repo; none is typed by hand.
> See [docs/timeline.md](docs/timeline.md).

## The headline

**Washington avoided about 38% of its industrial electricity use over 2001 to
2010, relative to a synthetic control built from 39 untreated states.** That is
a mean annual gap of roughly 44,000 billion Btu.

It does not reach conventional statistical significance on the pre-registered
test statistic, and the reason is instructive rather than fatal. What supports
it is not the permutation test:

| Evidence | Value |
|---|---|
| Avoided energy use, registered specification | 38.3% |
| Rank among 40 units on avoided energy use | 1st of 40 |
| Rank on the pre-registered RMSPE ratio | 11th of 40, p = 0.275 |
| Effects manufactured by backdating into quiet periods | up to 13% |
| Share of the bottom-up engineering estimate accounted for | 71% to 93% |

The engineering figure is the one that matters most, and it depends on no donor
pool, no counterfactual and no estimator. Washington's six smelters carried
about 1.07 million tonnes of capacity, implying 47,000 to 62,000 billion Btu a
year at published specific energy consumption. Two independent calculations
agreeing within 30% is the firmest evidence in the project, and it came from a
capacity list and a conversion factor.

## A second case, and a null

Notebook `07` applies the same machinery to **Initiative 937**, Washington's
Energy Independence Act, whose conservation targets bound qualifying utilities
from January 2010. The design and the test statistic were both registered
before that data was opened, in
[ADR-0007](docs/adr/0007-second-case-design-initiative-937.md) and
[ADR-0006](docs/adr/0006-test-statistic-registered-before-the-second-case.md).

**It found nothing, and the reason is worth more than the estimate.** The
synthetic control reports a 3.4% reduction in residential electricity per head.
The registered test does not reject, at p = 0.304 against a floor of 0.043. And
backdating the intervention into the 1990s manufactures effects of up to 5.4%,
larger than the measured one. The first case passed that same check with 38%
against a 13% floor. Here the estimate sits below the design's own noise, so
the honest conclusion is that this design could not have detected an effect of
the size the policy plausibly produced.

The same data supports 19% saved, 3% saved, or 21% added, depending only on how
a seventeen-year convergence of Washington toward its donor pool is handled.
That convergence stopped in 2002, eight years before the policy, which the
notebook establishes by fitting the trend on sub-windows rather than accepting
the r-squared of 0.96 that a single line through two regimes produces.

Notebook `07` closes with a portable checklist, fifteen items in three phases,
each of which earned its place by going wrong somewhere in this repo.

## The intervention

In December 2000 Kaiser Aluminum announced it would idle its Mead smelter near
Spokane and resell its Bonneville Power Administration electricity, expecting
about $52 million. Mead was down from January 2001. By that summer all ten
Pacific Northwest primary aluminum smelters were shut or running
intermittently, and BPA had cut supply to smelters to roughly 40% of demand,
about 1,425 average megawatts of a 3,150 megawatt regional load.

Washington industrial electricity consumption, from EIA SEDS:

| Year | Change |
|---|---|
| 1999 | +5.0% |
| 2000 | -10.4% |
| 2001 | **-45.4%** |
| 2002 | -18.3% |

The 2001 fall is the largest single-year move in the 1960 to 2024 record. The
question this repo asks is the M&V question, not the descriptive one: **how
much of that was avoided energy use attributable to the intervention, measured
against a credible adjusted baseline?**

## Why it is an M&V problem, not just a causal inference problem

Framed in IPMVP terms this is **Option C, whole facility**, scaled up. The
state is the facility, SEDS is the utility bill, and the counterfactual is the
adjusted baseline. A smelter closing is the textbook non-routine event, the
kind of change in a static factor that M&V normally treats as a nuisance to
adjust away. Here it is the treatment.

The vocabulary maps cleanly in both directions, and making that map explicit is
the point of the project. Baseline period and reporting period are the same
discipline as pre-period and post-period. Routine adjustments are covariates.
Spillover and net-to-gross in programme evaluation are interference and the
stable unit treatment value assumption in causal inference. Fractional savings
uncertainty is a confidence interval.

## What the project set out to show, and what it found instead

The registered hypothesis, written before any estimate existed, was that **the
donor pool decision would dominate the estimator choice**. The 2000 and 2001
Western energy crisis was regional, Oregon and Montana curtailed their smelters
in the same months as Washington, and those two states are simultaneously
Washington's nearest neighbours and among the most treated units in the sample.
An unrestricted optimiser should therefore reach for exactly the states that
invalidate the comparison. [ADR-0003](docs/adr/0003-donor-pool-excludes-states-hit-by-the-same-shock.md)
excluded them before the first estimate was produced.

**That hypothesis is refuted, and the refutation is the more interesting
result.** Measured across eight estimators and six designs in notebook `06`:

| Design lever | Points it moves the headline |
|---|---|
| Which single comparison state, using difference in differences | 71.0 |
| Matching criterion, best against runner-up | 23.8 |
| Reporting period end date, 2005 against 2015 | 15.5 |
| **Which estimator, out of eight** | **15.2** |
| Leaving one donor out | 11.6 |
| Outcome series, industrial electricity against total industrial energy | 8.8 |
| **Donor pool exclusion rule, ADR-0003** | **2.1** |

The pre-registered donor pool rule is the *smallest* lever measured. The
mechanism was real, and Montana lost 48.7% of its industrial electricity in
2001 against Washington's 45.4%, which makes it a treated unit wearing a
control's label. But under level matching the optimiser never reaches for it:
Oregon, Montana and Idaho take zero weight even when offered, because 39 donors
fitted on 30 baseline years already span whatever they would contribute.

The broader claim survives in a changed form. Three design decisions beat the
estimator choice, and the two largest are the ones a methods section almost
never records: which comparison unit was used, and where the reporting period
was cut off.

## Methods compared

Eight estimators against the same event and the same data, implemented in
`src/mvbaseline/estimators.py` behind one interface rather than pulled from
five packages that disagree about periods, scaling and defaults.

| Method | Avoided % | Baseline fit % |
|---|---|---|
| ASHRAE Guideline 14 trend baseline | 49.1 | 8.52 |
| Interrupted time series | 49.1 | 8.52 |
| Two-way fixed effects | 48.7 | 10.97 |
| Structural time series, local level with a donor regressor | 44.9 | 7.73 |
| Synthetic difference in differences | 43.7 | 8.69 |
| Synthetic control | 38.3 | 6.85 |
| Augmented synthetic control | 37.2 | 5.89 |
| Matrix completion | 33.9 | 6.93 |

Three results from that table are worth stating plainly.

**There are seven distinct estimators, not eight.** Interrupted time series
with a level and a slope shift is *algebraically* the Guideline 14 trend
baseline, because the segmented fit lets the reporting period have its own
line and so the pre-period coefficients come from pre-period data alone. They
agree to six decimal places and a test asserts the identity, so the agreement
cannot be presented as corroboration.

**The 15.2 point spread is one axis, not seven opinions.** The correlation
between baseline fit and reported effect is 0.78. Methods that fit donor
weights to the baseline average 36.4%; methods that do not average 48.9%. That
12.5 point gap is most of the spread, and it is a pre-trend the design either
corrects or charges to the intervention. Averaging across these methods would
average across a known bias.

**An external bound rejects the top of the range.** The trend baseline and
two-way fixed effects imply an annual saving of 109% to 111% of the deemed load
of every smelter Washington shut, which is impossible regardless of how the
estimate was produced.

## What went wrong, reported rather than tidied away

A study that only reports what worked is not evidence of anything. These are in
the notebooks, not hidden in commit messages.

- **Parallel trends fails.** Washington drifts down against the donor average
  at 0.93 log points a year across the whole baseline, 28 log points over
  thirty years, in the direction that inflates the estimate. Correcting it
  moves the panel estimate from 49.1% to 38.1%.
- **The donor weights are not identified.** With 39 donors and 30 baseline
  years, removing Maryland costs 2.1% of baseline fit and moves the headline
  8.5 points. No fit statistic computed on the baseline can choose between
  those specifications.
- **The elaborated specification failed its own test.** Adding seven structural
  predictors and fitting predictor weights gave a *worse* baseline fit at every
  search budget and an answer that moved ten points depending on how many times
  the optimiser was restarted. [ADR-0005](docs/adr/0005-predictor-set-for-the-synthetic-control.md)
  is kept as a record of what was tried.
- **The pre-registration was incomplete.** Three ADRs locked the treatment
  year, the donor pool and the outcome. Nobody registered the *test statistic*,
  which turns out to move the p-value from 0.025 to 0.275 across four
  defensible choices. The registered one is the least favourable and it is the
  one reported.
- **Fit statistics point the wrong way, four separate times.** Guideline 14
  passes 34 of 39 untreated states. The contaminated donor pool fits better
  than the clean one. The test statistic penalises the treated unit for a
  mediocre fit by dividing by it. Matrix completion posts the best baseline fit
  in its column while reporting an estimate twice everyone else's.

## Data

**EIA State Energy Data System** is the only source. Consumption by state,
sector and source, 1960 onward, fetched by `mvbaseline fetch seds` and never
committed. See the dataset card in [docs/data/](docs/data/).

NOAA degree days, BEA state output and BLS manufacturing employment were all
considered as predictors and all rejected, for reasons recorded in
[ADR-0005](docs/adr/0005-predictor-set-for-the-synthetic-control.md). Briefly:
industrial load is not weather sensitive and aluminium smelting least of all;
SEDS carries real state GDP only from 1997, which is two years of a thirty-year
baseline; and manufacturing employment is a consequence of the curtailment, so
adjusting for it would adjust away the treatment.

**Never sum SEDS component codes.** `TEICB` is the published industrial total
and the other 53 codes ending in `ICB` are its parts. Summing them all double
counts by 4.17x, by a different factor in every state.

## Reproducing

```powershell
uv sync
uv run mvbaseline fetch seds
.\make.ps1 test
.\make.ps1 nb      # execute every notebook with papermill
.\make.ps1 site    # render the executed notebooks to reports\_site
```

## Contents

- `notebooks/`: the argument, in order. Start at `00_problem_definition`.
- `src/mvbaseline/`: the implementation. Notebooks orchestrate and narrate;
  nothing that encodes a decision lives in a notebook.
- `tests/`: 164 tests, mostly on panels whose right answer is known by
  construction. Several caught real bugs before publication, including a
  matrix completion routine that scaled columns using the very cells its mask
  was meant to hide.
- `docs/adr/`: the decisions, including the pre-registered design and the
  records of the ones that did not survive contact with the data.
- `docs/standards/`: the engineering and validation rules this repo follows.
- `docs/data/`: dataset cards.

## Licence

MIT for the code. The datasets are covered by their own terms and are **not**
redistributed here. The fetch command downloads them from source.
