# ADR-0005: The predictor set is built from SEDS only, and excludes state GDP

- **Status:** Accepted
- **Date:** 2026-09-08
- **Deciders:** JT Moeller

## Context

Notebook `03` fitted the synthetic control on the pre-treatment outcome path
alone, with every baseline year weighted equally. That makes the predictor
weight matrix `V` the identity and reduces the problem to constrained least
squares on one series. The simplification was stated rather than hidden, and
notebook `03` then found something that makes it hard to leave in place: with
39 donors and 30 baseline years the donor weights are not identified, and
removing a single donor moves the headline by 8.5 percentage points while
costing 2.1% of baseline fit.

Adding predictors is the standard response. Abadie, Diamond and Hainmueller
(2010) match on a vector of covariates and outcome lags, with `V` estimated so
that the emphasised predictors produce a counterfactual tracking the outcome
before treatment. More matching targets means fewer donor combinations that
fit them all, which is exactly the constraint the notebook `03` finding calls
for.

`docs/timeline.md` deliberately did not fetch external covariates in notebook
`01`, on the grounds that choosing a predictor set changes the estimate and so
belongs with the estimator that uses it. This is that decision.

The candidates considered were NOAA heating and cooling degree days, BEA real
state GDP and personal income, BLS manufacturing employment, and series
already inside the registered SEDS extract.

## Decision

The predictor set is `PREDICTOR_SPEC` and `OUTCOME_LAG_WINDOWS` in
`mvbaseline.config`, fixed before the estimate was produced:

**Three outcome lags.** Baseline sub-period means of `ESICB` over 1970-1979,
1980-1989 and 1990-1999. Matching on several lags rather than one pooled mean
forces the counterfactual to reproduce the shape of the baseline and not
merely its average.

**Seven structural predictors,** every one a baseline-period mean of a series
already in the extract:

| Predictor | Series | Why |
|---|---|---|
| Population | `TPOPP` | Scale, and the only demographic control available across the whole baseline |
| Commercial electricity | `ESCCB` | Non-industrial activity. Notebook `02` established that the smelters do not drive it, which is the property this needs |
| Industrial share of total energy | `TEICB / TETCB` | How industrial a state's economy is, without measuring output |
| Electric share of industrial energy | `ESICB / TEICB` | Electro-intensity. The characteristic that made Washington exposed |
| Gas share of industrial energy | `NGICB / TEICB` | Fuel mix |
| Petroleum share of industrial energy | `PAICB / TEICB` | Fuel mix |
| Coal share of industrial energy | `CLICB / TEICB` | Fuel mix |

Ratios are computed on baseline-period totals rather than as means of annual
ratios, so one small-denominator year cannot dominate. Predictors are
standardised to unit standard deviation across units before `V` is fitted,
otherwise `V` would be spent on whichever predictor has the largest numbers.

**Real state GDP is excluded, and no external source is fetched.** Two rules
decide what may enter: the predictor must be observable across the baseline
period, and it must not be a consequence of the treatment.

## Alternatives considered

| Option | Why it was plausible | Why it was rejected |
|---|---|---|
| BEA real state GDP from SEDS (`GDPRX`) | The obvious economic control, and it is already in the extract, so no new retrieval | It begins in **1997**. Two years of a thirty-year baseline is not a covariate. Including it would silently restrict the baseline or require imputing 27 years |
| Splice the pre-1997 SIC-based BEA state product series onto the NAICS-based one | Would give GDP back across the whole baseline | The classification change is a break in the series, and the vintages are not comparable at the industry level that matters here. A splice would put a discontinuity a few years before the intervention, which is the worst possible place for one |
| NOAA heating and cooling degree days | The canonical M&V routine-adjustment variable, and Guideline 14 baselines are built on it | Industrial load is far less weather sensitive than residential or commercial load, and aluminium smelting is a continuous electrolytic process that is essentially weather independent. Notebook `02` already showed a commercial-electricity routine adjustment moving the placebo median by less than a point. A new data source, a new dataset card and a new retrieval date, for a predictor with no mechanism |
| BLS manufacturing employment | Available back to the 1970s, and closer to the mechanism than GDP | Employment in the treated industry is a consequence of the curtailment. Even measured only in the baseline it is the closest available proxy for industrial output, which notebook `02` established would adjust away the intervention itself |
| Industrial output or value added directly | The variable that genuinely tracks the confounder | Same objection, stated in notebook `02`: adjusting for output adjusts away the treatment. This is the one predictor that is ruled out on principle rather than availability |
| Keep the outcome path alone, as in notebook `03` | Already implemented, already reported, needs no new decision | Leaves identification resting on one series, which notebook `03` showed to be too weak a basis for a headline |

## Consequences

**Good:** the predictor set adds no data source, no retrieval date and no
dataset card, so nothing about reproducibility changes. Every entry is a
baseline-period mean, so reporting-period information cannot leak in. The
economic control most readers will ask about is excluded for a stated reason
rather than by omission.

**Bad:** there is no economic activity control in the specification. If
Washington's industrial base was diverging from the donor pool for reasons
unrelated to electricity, the predictor set cannot see it. Notebook `04`
established that such a divergence exists, at 0.93 log points a year across
the baseline, so this is a live limitation and not a hypothetical one. It is
also the reason notebook `06` has to compare specifications rather than
declare one correct.

**Also bad, and found while implementing it:** `V` is frequently not
identified. On the test panel in `tests/test_inference.py` the outer search
returns a `V` loading almost entirely on a pure noise predictor, achieving a
pre-treatment error identical to the informative `V` and selecting the same
donor weights. The outer objective is flat. A reported `V` is therefore one
point from a set the data cannot distinguish, and notebook `05` reports it as
a diagnostic rather than as an estimated quantity. This is the same
non-identification notebook `03` found in `W`, one level up.

**Revisit if:** a state-level industrial output series on a consistent
classification back to 1970 becomes available, in which case the
adjusting-away-the-treatment objection should be confronted directly with an
instrument rather than avoided; or if notebook `07`'s second case has a
weather-sensitive outcome, where degree days would earn their place.
