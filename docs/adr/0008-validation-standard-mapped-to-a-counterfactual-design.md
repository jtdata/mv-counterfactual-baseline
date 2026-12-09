# ADR-0008: The validation standard, mapped to a one-treated-unit counterfactual design

- **Status:** Accepted
- **Date:** 2026-12-09
- **Deciders:** JT Moeller
- **Amends:** `docs/standards/validation.md`, `docs/standards/coding.md` and
  `docs/standards/notebooks.md`, which were copied unchanged from the first
  portfolio project, a churn classifier. Does not disturb any result.

## Context

The portfolio keeps its standards in each repo so a reader can see the rules
the code follows, and records any divergence from the origin copy as an ADR.
The origin copy was written for a binary classifier: a feature as-of date, a
label window, ranking and calibration metrics, censored labels. Published
unchanged here, it reads as a set of rules this repo does not follow, because
most of them have no object in a study with one treated unit, annual data and
no predictions.

The discipline underneath carries over. Both settings are about keeping the
future out of what is fitted, and about reporting the honest number beside the
flattering one. What changes is the vocabulary and the instrument.

## Decision

Rewrite `docs/standards/validation.md` for this design, item by item:

| Origin rule (classifier) | Here | Status |
|---|---|---|
| Validate by time, never by random split | Baseline period before the intervention, reporting period after | Applies, unchanged |
| Timeline diagram before code | The period diagram in notebook `00` (`reports/figures/study_periods.png`) | Applies |
| Explicit gap between as-of date and label window | Withheld anticipation window: one year in the first case (ADR-0002), three in the second (ADR-0007) | Applies, renamed |
| Features computed as-of, enforced in code | Donor weights, predictor weights and matching scores fitted on baseline years only; a test perturbs the reporting period and asserts the matching scores do not move (`tests/test_did.py`) | Applies, renamed |
| Rolling-origin backtest | Placebo in time: the intervention backdated into quiet baseline windows (notebooks `05`, `07`), plus the reporting-period end varied (notebook `06`) | Applies, by analogy |
| Maturity check on features | Data provenance: SEDS is largely estimated rather than metered and carries no cell-level flags (notebook `01`) | Applies, weaker |
| Ranking metric with a calibration metric | Every estimate ships with placebo-in-space inference on the registered statistic, its p-value, and the smallest attainable p-value; baseline fit is reported beside every estimate | Replaced |
| Report the uncorrected metric beside the corrected one | The registered statistic is reported even where a different one is more favourable; raw and drift-adjusted estimates appear together | Applies, unchanged |
| Expected value at a decision threshold | No decision threshold. The external check is the engineering estimate of the deemed smelter load (notebook `02`) | Does not apply |
| Calibration of probabilities | No probabilities are produced | Does not apply |
| Event date versus record date for labels | The treatment date is taken from the statute or the documented curtailment, not the headline (ADR-0002, ADR-0007) | Applies, renamed |
| Censored entities are not negatives | No labels | Does not apply |
| Run the `leakage-audit` skill | The repo's `validation-reviewer` agent, with checks for periods, reporting-period leakage, donor pool, aggregation, inference, both outcomes and prose | Replaced |

Two smaller divergences from the origin copy, recorded here rather than left
silent:

- `coding.md` asks every script that produces a reported number to write it to
  a file under `reports/`. This repo's notebooks print their results and the
  prose copies the printed output, checked by review against the executed
  notebooks. Writing results files is the stronger practice and is the
  revisit condition below.
- `coding.md` and `notebooks.md` used the classifier's module names and an AUC
  chart title as examples. They are replaced with this repo's own.

## Consequences

**Good:** the published standard describes what the code actually does, and a
reader can check each rule against a named notebook, test or ADR.

**Bad:** the standards in this repo are no longer a verbatim copy of the origin
project's, so a change to the shared standard has to be mapped again here
rather than copied.

**Revisit if:** notebooks begin writing their headline results to
`reports/results_*.json`, at which point the `coding.md` divergence above can
be removed and the site can read its numbers from those files.
