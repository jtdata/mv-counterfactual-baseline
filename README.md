# What did the aluminum shutdown actually avoid?

A counterfactual baseline study at the scale of a state economy. It estimates
how much industrial electricity Washington did not use after the 2001 Pacific
Northwest aluminum smelter curtailment, using annual state totals and a
comparison group built from other states. It then measures how much of that
answer comes from the estimator and how much from decisions made before any
estimator runs.

By [JT Moeller](https://github.com/jtdata). **[Read it as a case study](https://jtdata.github.io/mv-counterfactual-baseline/)**,
or take just [the portable checklist](https://jtdata.github.io/mv-counterfactual-baseline/checklist.html).

[![Median and largest shift in avoided energy use for each design lever, from the outcome series down to the donor pool rule](reports/figures/compare_design_levers.png)](https://jtdata.github.io/mv-counterfactual-baseline/)

## What this demonstrates

- **Causal inference with one treated unit.** Synthetic control, difference in
  differences with an event study, synthetic difference in differences,
  augmented synthetic control, matrix completion and a structural time series,
  implemented behind one interface in `src/mvbaseline/` rather than pulled from
  packages, so the mechanism is visible and tested.
- **Inference that does not pretend.** Placebo permutation across donors, the
  smallest attainable p-value beside every p-value, and placebo in time to
  measure the noise a design invents where nothing happened.
- **Pre-registered design, reported honestly.** Treatment date, donor pool,
  outcome and test statistic fixed by decision record before the estimate, and
  the places the pre-registration proved wrong reported rather than tidied.
- **Design sensitivity.** Eight estimators across six designs, showing that
  choices nobody usually records move the answer more than the estimator.
- **Energy domain judgement.** M&V and programme evaluation vocabulary mapped
  to causal inference; a test of ASHRAE Guideline 14's fit statistics on states
  where the true effect is zero; an engineering estimate of the smelter load
  that checks the statistics without any counterfactual.
- **Data and engineering hygiene.** A double-counting trap in EIA's State
  Energy Data System found and fenced off in code, a tested package, decision
  records, and headline numbers written to results files that the published
  site reads instead of retyping.
- **A published null.** A second, smaller policy case that the same machinery
  could not detect, with the reason measured rather than assumed.

## Scope

The study borrows the measurement and verification (M&V) frame on purpose, but
it is not M&V as a practitioner usually does it. There is no building, no
measurement boundary, no efficiency measure, no weather model, and only one
treated unit. [How this fits M&V, and where it does
not](#how-this-fits-mv-and-where-it-does-not) says exactly where the analogy
holds and where it breaks.

Building-scale M&V is the subject of a companion repository,
`mv-savings-uncertainty`, not yet public. That study works on hourly meter data
for individual buildings, where simulated retrofits give a known true saving to
score each method against. This one works at policy scale on yearly state
totals, where the true counterfactual is never observed and the evidence has to
come from placebos and an engineering cross-check instead.

> **Status:** complete. All nine notebooks, `00` to `08`, are written and
> run. The treatment year, donor pool and outcome were pre-registered in
> [ADR-0002](docs/adr/0002-treatment-year-and-anticipation.md) through
> [ADR-0004](docs/adr/0004-outcome-series-and-published-totals.md) before any
> estimate existed. Later decisions, from
> [ADR-0005](docs/adr/0005-predictor-set-for-the-synthetic-control.md) on, say
> when they were made, and the results below include the places where the
> pre-registration turned out to be wrong. Every result here is copied from a
> notebook's output; the historical figures under The intervention are cited
> to their sources.
> See [docs/timeline.md](docs/timeline.md).

## The headline

**Washington avoided about 38% of its industrial electricity use over 2001 to
2010, relative to a synthetic control built from 39 untreated states.** That is
a mean annual gap of roughly 44,000 billion Btu.

Read "avoided" literally. This is load that left the grid because smelters
stopped producing, not energy saved by doing the same work more efficiently.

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
from January 2010. The test statistic was registered in
[ADR-0006](docs/adr/0006-test-statistic-registered-before-the-second-case.md),
committed before the notebook existed. The design is
[ADR-0007](docs/adr/0007-second-case-design-initiative-937.md), written before
the data was opened but committed together with the notebook, so the git
history can confirm the order for the statistic and not for the design.

**It found nothing, and the reason is worth more than the estimate.** The
synthetic control reports a 3.4% reduction in residential electricity per head.
The registered test does not reject, at p = 0.304 against a floor of 0.043. And
backdating the intervention into the 1990s manufactures effects of up to 5.4%,
larger than the measured one. The first case passed that same check with 38%
against a 13% floor. Here the estimate sits below the design's own noise, so
the honest conclusion is that this design could not have detected an effect of
the size the policy plausibly produced.

The same data supports 19% saved, 3% saved, or 21% added, depending only on how
Washington's convergence toward its donor pool is handled. Fitted on
sub-windows, that convergence runs from 1990 to 2001 and is flat from 2002,
eight years before the policy, while a single line through the whole baseline
reports an r-squared of 0.96. The 2002 break was chosen by looking at the
series, not by a formal break search, so treat it as exploratory.

**A third look, with Washington's own utilities as the comparison.** The
state design could not tell "no effect" from "too noisy to see one", so
notebook `08` uses the statute's own line: Initiative 937 binds only utilities
with more than 25,000 customers, and Washington's smaller utilities share the
state's climate, prices and hydro system. The design, including the groups,
was registered in
[ADR-0009](docs/adr/0009-utility-level-design-for-initiative-937.md) and frozen
from customer counts before any sales figure was read. This comparison passes
the test the state one failed: the baseline gap is flat, and backdating
invents at most 0.6%. The registered estimate is 1.4% less residential use
per customer at the 16 qualifying utilities than at the 15 others, p = 0.352,
so the registered result is again no detectable effect, now from a design that
could have seen a modest one. Weighted by customers, a registered secondary,
the estimate is 8.1% (p = 0.034): the largest utilities may have cut more. That
is reported as a pattern for a future registered test, not promoted to the
finding.

Notebook `07` closes with a portable checklist, fifteen items in three phases,
each of which earned its place by going wrong somewhere in this repo.

## The intervention

In December 2000 Kaiser Aluminum announced it would idle its Mead smelter near
Spokane and resell its Bonneville Power Administration electricity, expecting
about $52 million. Mead was down from January 2001. By that summer all ten
Pacific Northwest primary aluminum smelters were shut or running
intermittently, and BPA had cut supply to smelters to roughly 40% of demand,
about 1,425 average megawatts of a regional load of 3,150 average megawatts.
These historical figures are cited to their sources in notebook `00`.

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

## How this fits M&V, and where it does not

**What carries over.** The question is the M&V question: avoided energy use,
the adjusted baseline minus what was actually used in the reporting period. The
period structure is M&V's: a baseline period, an excluded period while the
change was under way (here the anticipation year, 2000), and a reporting
period. The data is whole-unit metered totals rather than isolated equipment,
which is the idea behind IPMVP Option C. ASHRAE Guideline 14's fit statistics
are computed in notebook `02` so that they can be tested. The vocabulary maps in
both directions: baseline and reporting periods are pre-period and post-period,
routine adjustments are covariates, spillover and net-to-gross in programme
evaluation are interference and the stable unit treatment value assumption in
causal inference, and fractional savings uncertainty is a confidence interval.

**What does not.** Almost everything about the setting is unusual for M&V:

| Typical M&V project | This study | What follows from the difference |
|---|---|---|
| A building or facility inside a measurement boundary | A state's whole industrial sector | No boundary to draw. Anything else that changed in the sector is inside the estimate, which is why the estimand is the net change on the meter |
| An efficiency measure: the same work done with less energy | A curtailment: production stopped | The avoided energy is lost output, not efficiency. The nearest real M&V analogue is settling a load curtailment or demand response payment, which is close to what BPA's buyback contracts were |
| Monthly bills or hourly interval data | Annual totals, 30 baseline years | Guideline 14's thresholds were written for monthly and hourly building models. Applied to 30 annual points they are put under test here, not relied on, and they fail the test (notebook `02`) |
| Weather is the main routine adjustment | No weather model. Smelting load does not respond to weather ([ADR-0005](docs/adr/0005-predictor-set-for-the-synthetic-control.md)) | The comparison group does the work that routine adjustment usually does |
| The baseline is projected from the unit's own history | The counterfactual is built from 39 other states | This is a comparison-group design (synthetic control, difference in differences), the toolkit of programme impact evaluation and econometrics, not the single-unit regression Option C usually means |
| The non-routine event is a nuisance to adjust away | The non-routine event is the treatment | The study measures the adjustment that standard M&V estimates least carefully |
| Many facilities, so stated uncertainty can be checked | One treated unit | Conventional standard errors do not apply. Inference is by placebo permutation across the donor states |

The accurate label is a **policy-scale impact evaluation that uses M&V's
counterfactual logic and vocabulary**. The second case, Initiative 937, is
nearer to ordinary efficiency evaluation, because it is a conservation mandate
measured on residential electricity per head, but it is still a state-level
comparison-group design.

The frame is kept anyway, because the failures this repo documents are the
ones that affect building-scale M&V too: fit statistics that pass while the
estimate is biased, a comparison choice that nobody records, and a
reporting-period end date that moves the answer. They are easier to see here,
where the treated unit is large and the effect is unmistakable.

## What the project set out to show, and what it found instead

The registered hypothesis, written before any estimate existed, was that **the
donor pool decision would dominate the estimator choice**. The 2000 and 2001
Western energy crisis was regional, Oregon and Montana curtailed their smelters
in the same months as Washington, and those two states are simultaneously
Washington's nearest neighbours and among the most treated units in the sample.
An unrestricted optimiser should therefore reach for exactly the states that
invalidate the comparison. [ADR-0003](docs/adr/0003-donor-pool-excludes-states-hit-by-the-same-shock.md)
excluded them before the first estimate was produced.

**By the typical shift that hypothesis is refuted, and the refutation is the
more interesting result.** Notebook `06` puts every design lever the project
measured on one scale: the absolute shift in the headline between each
defensible alternative and the default choice, summarised by the median and the
largest shift. A range would favour levers with many alternatives, and an
average across estimators would let opposite movements cancel, so neither is
used.

| Design lever | Alternatives | Median shift, points | Largest shift, points |
|---|---|---|---|
| Outcome series, industrial electricity or total industrial energy | 7 | 13.6 | 33.4 |
| Which single comparison state, using difference in differences | 39 | 8.4 | 48.2 |
| Reporting period end, 2005 or 2015 instead of 2010 | 14 | 7.5 | 16.6 |
| **Which estimator, against the synthetic control** | **6** | **6.0** | **10.8** |
| Scale-free or level matching | 1 | 4.8 | 4.8 |
| Which matching criterion picks the comparison state | 4 | 4.0 | 6.5 |
| Dropping the top-weighted donor | 6 | 3.1 | 9.4 |
| Leaving one weighted donor out | 6 | 3.0 | 8.4 |
| **Donor pool exclusion rule, ADR-0003** | **6** | **1.6** | **12.8** |

The pre-registered donor pool rule is the smallest lever by median shift. The
mechanism was real, and Montana lost 48.7% of its industrial electricity in
2001 against Washington's 45.4%, which makes it a treated unit wearing a
control's label. But under level matching the synthetic control never reaches
for it: Oregon, Montana and Idaho take zero weight even when offered, because
39 donors fitted on 30 baseline years already span whatever they would
contribute. The qualification is the last column. For matrix completion, the
one method here with no convexity constraint, the same rule moves the answer
by 12.8 points, more than the estimator lever's own worst case. A rule that is
nearly free for most methods and expensive for one is the estimator and design
interaction notebook `06` finds dominating its grid.

The broader claim survives in a changed form. Three design decisions move the
answer more than the estimator choice, and two of them are ones a methods
section almost never records: which comparison unit was used, and where the
reporting period was cut off. The largest, the outcome series, is partly a
change of quantity rather than of method, which is why both series are carried
throughout.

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

Four results from that table are worth stating plainly.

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

**Inference does not rescue the comparison.** Every estimator was put through
the same placebo test on the registered statistic. Three reject at the 10%
level: synthetic difference in differences, two-way fixed effects and the
structural time series, all among the higher estimates. The three lowest,
including the synthetic control, do not. Washington's own ratio barely moves
across methods; what moves is how each method treats the 39 placebo states.
Across all 42 cells of the estimator and design grid, the registered test
rejects in 16, clustered by estimator and reporting window, while Washington is
extreme on avoided energy use in 39. Every variant in notebooks `03`, `04`,
`06` and `07` now carries the same placebo test.

**An external bound rejects the top of the range.** The trend baseline and
two-way fixed effects imply annual avoided energy use of 109% to 111% of the
deemed load of every smelter Washington shut, which is impossible regardless of
how the estimate was produced.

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
industrial load is not weather sensitive and aluminum smelting least of all;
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
- `tests/`: 211 tests, mostly on panels whose right answer is known by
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
