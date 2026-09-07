# What did the aluminum shutdown actually save?

A measurement and verification study that estimates avoided energy use from a
known intervention, and shows that the choice of comparison group matters more
than the choice of estimator.

> **Status:** scaffolded, not yet analysed. The design is fixed and recorded in
> [ADR-0002](docs/adr/0002-treatment-year-and-anticipation.md) through
> [ADR-0004](docs/adr/0004-outcome-series-and-published-totals.md) before any
> estimate exists. No result is published here yet, and none will be typed by
> hand when it is. See [docs/timeline.md](docs/timeline.md).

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

The 2001 fall is the largest single-year move in the 1960 to 2022 record. The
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

## The finding the project is built around

The 2000 and 2001 Western energy crisis was regional. California, Oregon,
Washington and Montana were hit together, and the Oregon and Montana smelters
curtailed in the same months as the Washington ones.

So the states that most resemble Washington are the states that were also
treated. An unrestricted synthetic control weights them heavily, because
minimising pre-treatment distance tells it to, and absorbs part of the
treatment into its own counterfactual. The effect is biased toward zero, and
nothing in the fit statistics warns you. Pre-treatment fit gets *better*, not
worse, which is what makes it dangerous.

The study fits both pools and reports the difference.
See [ADR-0003](docs/adr/0003-donor-pool-excludes-states-hit-by-the-same-shock.md).

## Methods compared

Eight estimators against the same event and the same data, with the donor pool
varied alongside so the two sources of variation can be told apart.

| Method | Why it is here |
|---|---|
| ASHRAE Guideline 14 regression baseline | The M&V industry default |
| Interrupted time series | Single unit, no donors needed |
| Difference-in-differences | The panel workhorse |
| Synthetic control | Abadie, Diamond and Hainmueller |
| Augmented synthetic control | Corrects poor pre-treatment fit |
| Synthetic difference-in-differences | Unit and time weights together |
| Bayesian structural time series | Credible intervals from a state space model |
| Matrix completion | Athey and co-authors, MC-NNM |

The hypothesis, stated before the work rather than after: the spread across
estimators will be smaller than the spread between the contaminated and clean
donor pools. If so, the design decision dominates the modelling decision, which
is the more useful result.

## Data

- **EIA State Energy Data System.** Consumption by state, sector and source,
  1960 onward. Fetched by `mvbaseline fetch seds`, never committed.
- **NOAA NCEI nCLIMDIV.** State heating and cooling degree days, for routine
  adjustments.
- **BEA regional accounts** and **BLS Current Employment Statistics.** State
  output and manufacturing employment, as predictors.

## Reproducing

```powershell
uv sync
uv run mvbaseline fetch seds
.\make.ps1 test
.\make.ps1 nb
```

## Contents

- `notebooks/`: the argument, in order. Start at `00_problem_definition`.
- `src/mvbaseline/`: the implementation.
- `docs/adr/`: the decisions, including the pre-registered design.
- `docs/standards/`: the engineering and validation rules this repo follows.

## Licence

MIT for the code. The datasets are covered by their own terms and are **not**
redistributed here. The fetch command downloads them from source.
