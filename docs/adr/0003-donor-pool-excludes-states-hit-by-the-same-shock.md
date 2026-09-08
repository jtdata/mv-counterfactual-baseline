# ADR-0003: The donor pool excludes states treated by the same shock

- **Status:** Accepted
- **Date:** 2026-09-07
- **Deciders:** JT Moeller

## Context

Every counterfactual estimator here builds Washington's baseline from other
states. All of them assume no interference between units, the stable unit
treatment value assumption: a control state's outcome must not be affected by
the treatment applied to Washington, or by whatever caused it.

That assumption fails here, and it fails in the worst possible way, because it
fails hardest for the states that look most similar.

The 2000 and 2001 Western energy crisis was regional. California, Oregon,
Washington and Montana were affected together. Columbia Falls Aluminum in
Montana and the Oregon smelters at Troutdale and The Dalles curtailed in the
same months as the Washington plants, for the same reason and under the same
BPA contracts. Oregon and Montana are therefore simultaneously the nearest
neighbours to Washington on any pre-treatment distance and among the most
heavily treated units in the sample.

An unrestricted optimiser will weight them heavily, because that is what
minimising pre-treatment distance tells it to do. The synthetic control then
absorbs part of the treatment into its own counterfactual, the estimated gap
narrows, and the effect is biased toward zero. Nothing in the fit statistics
warns about it. Pre-treatment fit will look excellent, because the
contaminated donors track Washington well right up to the moment they stop
being valid.

This is the same failure that programme evaluation calls spillover, and it is
why net-to-gross ratios exist. Naming the equivalence is part of the point of
the project.

## Decision

`CONTAMINATED_DONORS` excludes Oregon, Montana, Idaho, California, Nevada,
Arizona, Utah, Wyoming, New Mexico and Colorado. The first four are the states
directly named in the crisis and the smelter record; the remainder are the rest
of the Western Interconnection, excluded because the wholesale market that
transmitted the shock is the interconnection, not the state.

`STRUCTURAL_EXCLUSIONS` removes Washington itself, the US aggregate row, and
the District of Columbia.

The exclusion list is fixed here, before the first estimate is produced, and
asserted in `tests/test_panel.py`.

`donor_pool` takes `exclude` as an argument, defaulting to the list above, so
notebook `03` can fit the contaminated pool deliberately and report both
numbers side by side. The bias is measured and shown, not asserted.

## Alternatives considered

| Option | Why it was plausible | Why it was rejected |
|---|---|---|
| Unrestricted donor pool, all 49 other states | Standard practice, and lets the algorithm choose. More donors usually means better pre-treatment fit | Guarantees the bias described above. Better pre-treatment fit is exactly what makes it dangerous, because the contaminated donors are the ones that fit best |
| Exclude only Oregon and Montana | The two states with confirmed smelter curtailments. Keeps a larger pool | Draws the line at the smelters rather than at the shock. California was the epicentre of the crisis, and Idaho sits inside the BPA service area |
| Exclude every state west of the Mississippi | Maximally cautious | Not grounded in a mechanism. The Eastern and Western Interconnections are the real boundary, and drawing a line on geography instead invites the charge that the pool was chosen for the answer |
| Keep all donors and add a control for wholesale price | Uses the information rather than discarding it | Requires a state-level wholesale price series back to 1970 that does not exist, and controlling for a post-treatment variable would introduce its own bias |

## Consequences

**Good:** the identifying assumption is stated, the violation is named, and the
size of the bias is measured rather than assumed away. The exclusion rule is
fixed before any estimate exists, so it cannot be tuned.

**Bad:** the donor pool loses ten states, several of which are genuinely
similar to Washington in industrial structure. Pre-treatment fit will be worse
than the contaminated version, and a reader who does not read this ADR may take
that as evidence the restricted specification is inferior. Notebook `03` has to
confront that directly.

**Revisit if:** a defensible measure of crisis exposure by state emerges, in
which case exposure could enter as a continuous covariate rather than a binary
include or exclude, or if the second case study in `07` needs a different pool
because its shock has a different geographic footprint.

## Outcome, measured in notebook `03`

Recorded after the fact. The decision above is unchanged and is not revisited
here; this section exists so the prediction and the result sit in the same
file.

**The mechanism was right.** Montana lost 48.7% of its industrial electricity
in 2001 against Washington's 45.4%. On this outcome it is more treated than the
treated unit, and using it as a control absorbs the effect exactly as argued.

**The prediction about the optimiser was wrong under the registered
specification.** Oregon, Montana and Idaho receive zero weight even when
offered. Returned to the pool one at a time, nine of the ten excluded states
improve the baseline fit by nothing measurable. They are redundant rather than
attractive: 39 donors fitted on 30 annual observations already span what they
would add. The full exclusion moves the headline by 1.7 points on `ESICB`, all
of it California.

**It binds hard under a scale-free match.** Index each state to its own
baseline mean and the excluded states take 41% of the weight, Montana the
largest single share, and the exclusion is worth 4.3 points on `ESICB` and 15.2
on `TEICB`. The contamination risk travels through the choice of matching
metric, which this ADR did not anticipate.

**The rule also missed one.** Minnesota fell 28.0% in 2001 for reasons
unrelated to the Western Interconnection, sits in the permitted pool with 19%
of the weight, and biases the estimate toward zero. A boundary drawn on a
transmission mechanism cannot catch a coincidence. Minnesota is not being added
to the exclusion list, because doing so after seeing the estimate would forfeit
what pre-registration is for.

**The prediction about fit held.** The contaminated pool fits the baseline
period better under both matching metrics, as this ADR warned it would.

**A larger problem surfaced that this ADR does not address.** Because there are
more donors than baseline years, the weights are not identified. Removing
Maryland costs 2.1% of baseline fit and moves the headline 8.5 points, and the
leave-one-out range spans nearly twelve points. That is wider than any
donor-pool decision recorded here. It is a specification question for notebook
`05`, not a donor-pool question, and it is why no estimate ships without
placebo inference.
