# Notebook sequence

The argument, in order. Each notebook answers one question and hands one thing
to the next.

| # | Notebook | Question it answers | Produces |
|---|---|---|---|
| 00 | `00_problem_definition` | What are we measuring, over what periods, and against what baseline? | The M&V frame (borrowed from IPMVP Option C) and where it stops fitting, the period diagram, the estimand in words, the constants in `config.py` |
| 01 | `01_data_and_traps` | What is in SEDS, and how does it mislead? | The analysis panel at `data/processed/panel.parquet`; the double-counting demonstration; the outcome choice; the donor-screening evidence `03` argues from |
| 02 | `02_naive_baselines` | What do the standard single-unit methods report? | Pre versus post difference; an ASHRAE Guideline 14 regression baseline with CV(RMSE) and NMBE. Both wrong on purpose |
| 03 | `03_donor_pool` | Which states may build the counterfactual? | The spillover argument; the first synthetic control; the measured bias from a contaminated pool under two matching metrics; the leave-one-out evidence that 39 donors on 30 baseline years leaves the weights unidentified |
| 04 | `04_did_and_event_study` | Do the pre-trends support a panel estimator, and when did the effect start? | The 71 point spread across single comparators; four matching criteria that pick four states; two-way fixed effects shown to be the mean of those comparisons; a failed parallel-trends test and the drift-adjusted estimate; an event study with placebo bands that dates the 2000 anticipation and the decay to 2010 |
| 05 | `05_synthetic_control` | What is the effect, and how confident can we be? | The retained headline estimate; the ADR-0005 predictor specification and the specification test it fails; placebo in space with the permutation p-value; the credibility ladder; placebo in time establishing a noise floor; a result that does not reject on the pre-registered statistic |
| 06 | `06_model_comparison` | Does the answer depend on the estimator or on the design? | Eight estimators (seven distinct) across six designs; the variance decomposition of the 48-cell grid; the 0.78 correlation between baseline fit and reported effect; every design lever in the project ranked; the engineering ceiling that rejects two methods |
| 07 | `07_second_case` | Does the method work when the effect is small? | Initiative 937 as a real efficiency policy, designed in ADR-0007 and tested on the statistic registered in ADR-0006; a null the backdating floor explains; the portable M&V checklist |

External covariates (NOAA degree days, BEA state output, BLS manufacturing
employment) are deliberately not fetched in `01`. Choosing a predictor set is
a decision that changes the estimate, so it belongs with the estimator that
uses it, recorded as its own ADR, in `05`.

## Working order

Build `00` through `03` before any estimate is produced. The donor pool
decision in `03` was expected to determine the headline, so it was settled and
recorded (ADR-0003) before `05` ran. Notebook `06` later found it one of the
smaller levers. `06` is the payoff and should not be started until
`05`'s single specification is trustworthy.

`07` is a genuinely different test: a small effect that may be zero. It came
back a null and is published as one. Its design is ADR-0007 and its test
statistic ADR-0006, both written before that data was opened, because notebook
`05` had found the statistic worth an order of magnitude in the p-value.

All eight notebooks, `00` to `07`, are written and run.

## Definition of done

- [ ] All notebooks run top to bottom from a fresh kernel
- [ ] Every number in the README written by a notebook, not typed
- [ ] Treatment date, donor pool and outcome fixed by ADR before first estimate
- [ ] Placebo inference reported alongside every point estimate
- [ ] Both outcome series carried through, not just the flattering one
- [ ] The portable checklist stands alone and is readable without the repo
