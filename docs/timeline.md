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
| 08 | `08_utility_level_case` | With Washington's own small utilities as the comparison, is there an effect the state design could not see? | The groups from ADR-0009's design-stage selection, reproduced from the raw files; the registered two-way fixed effects estimate with randomization inference; a flat pre-trend; the detection rule applied; the customer-weighted, synthetic-control and commercial secondaries |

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

All nine notebooks, `00` to `08`, are written and run.

## Definition of done

Checked 2026-12-09. Each item carries its evidence; an item stays open until
the evidence covers all of it.

- [x] All notebooks run top to bottom from a fresh kernel
  - `make.ps1 nb` on Windows and an independent Linux run, 2026-12-09: all
    eight executed by papermill with no errors.
- [ ] Every number in the README written by a notebook, not typed
  - Open. Every README number was checked against the executed outputs and
    matches, and the site reads its numbers from `reports/results_*.json`. But
    the README's own numbers are still copies, and the historical figures under
    The intervention are cited, not computed.
- [x] Treatment date, donor pool and outcome fixed by ADR before first estimate
  - ADR-0002, 0003 and 0004 were committed in `17d69c7` (2026-09-07 15:21),
    before the first estimator module in `34839ff` (17:31 the same day).
- [x] Placebo inference reported alongside every point estimate
  - Every estimate and every variant carries a placebo test on the statistic
    registered for its notebook, added 2026-12-09: the donor-pool, metric,
    outcome and leave-one-out variants in `03`; all 39 single comparators,
    the matching-criterion picks, the two-way fixed effects coefficient and
    the drift-adjusted estimate in `04`; every estimator and all 42 cells of
    the design grid in `06`; and the two-way fixed effects, drift-adjusted,
    leave-one-out and single-comparator variants in `07`. Estimates with no
    counterfactual path (the bare coefficient and the drift-adjusted figure)
    are tested on avoided energy use, and say so, as are the single-unit
    routine-adjustment variants in `02`.
  - One exception, by choice: the ADR-0005 predictor specification in `05`,
    which was rejected on its own specification test, has no placebo test.
    Each of its fits runs a nested optimiser, so a 40-unit placebo run would
    add several minutes per search budget to test an estimate the notebook
    does not use.
- [x] Both outcome series carried through, not just the flattering one
  - Notebooks `01` to `06` carry industrial electricity and total industrial
    energy; `02` gained the total-energy test on 2026-12-09. Notebook `07`
    carries both of its outcomes.
- [x] The portable checklist stands alone and is readable without the repo
  - Rewritten 2026-12-09 to define both cases and every term it uses, checked
    by an independent review, and published on its own page by the site build.
