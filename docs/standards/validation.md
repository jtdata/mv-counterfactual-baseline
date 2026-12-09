# Validation standards

This is the substantive standard of the repo; the others are hygiene. It is the
portfolio's shared validation standard mapped onto a counterfactual baseline
study with one treated unit. The mapping, rule by rule, is
[ADR-0008](../adr/0008-validation-standard-mapped-to-a-counterfactual-design.md).

## The default

The design is validated by time. Everything fitted, matched, weighted or scaled
uses the baseline period only. The reporting period is where the
counterfactual is unobserved, so any use of it before the estimate is
selecting on the outcome.

## Required elements of the design

1. **A period diagram.** Baseline period, withheld anticipation window,
   reporting period. Drawn before any code is written (notebook `00`). If the
   diagram cannot be drawn, the question is not yet defined.
2. **A withheld anticipation window** between the baseline and the reporting
   period, at least as long as the intervention was visibly under way before
   its nominal date. With no window, a partly treated year sits in the
   baseline and drags the counterfactual toward the treated unit.
3. **Baseline-only fitting, enforced in code.** Donor weights, predictor
   weights, matching scores and any normalisation are computed from baseline
   years. A test perturbs the reporting period and asserts nothing upstream of
   the estimate moves.
4. **Placebo in time.** Backdate the intervention into quiet baseline windows
   and report what the method invents there. That is this design's noise
   floor, and an estimate below it is not a finding.
5. **Provenance of the data.** State whether each series is metered, surveyed
   or modelled, and what that means for how precisely it can be read.

## Inference

- **No estimate without placebo inference.** One treated unit means
  conventional standard errors do not apply. Every point estimate ships with a
  permutation test across donors, the test statistic named in advance, its
  p-value, and the smallest p-value the donor count can produce.
- **Register the test statistic before the data is opened** (ADR-0006). Report
  the others beside it, with the registered one flagged.
- **Report baseline fit beside every estimate.** Fit to the baseline does not
  establish that the estimate is unbiased, and this repo shows several cases
  where better fit came with a worse estimate.
- **Report the uncorrected number beside the corrected one** whenever a design
  flaw is fixed, and the unfavourable statistic when it is the registered one.
  The gap is the finding; hiding it hides the point.

## Dates and units

- Take the treatment date from the statute or the documented event, not the
  headline. Record it by ADR before any estimate.
- Carry every registered outcome series through every notebook, not only the
  one with the larger effect.
- Never sum component series that have a published total.

## External checks

Find at least one number that needs no counterfactual, such as an engineering
estimate of the load removed, and report where each statistical estimate sits
against it.

## The audit

Before any result is reported, run the repo's `validation-reviewer` agent over
the notebook and the modules it uses. Record its findings, including the checks
that came back clean.
