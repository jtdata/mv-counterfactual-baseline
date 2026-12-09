# ADR-0009: A utility-level design for Initiative 937, registered before the data is fetched

- **Status:** Proposed. Accepted when JT commits it, which must happen before
  `data/raw/eia861/` holds any file.
- **Date:** 2026-12-09
- **Deciders:** JT Moeller
- **Extends:** [ADR-0007](0007-second-case-design-initiative-937.md). Does not
  replace it or any result in notebook `07`.

## Context

Notebook `07` returned a null for Initiative 937 at state level, and ADR-0007
records the reason it was always going to be hard: the 22 states without an
efficiency standard are clean on policy and unlike Washington in climate,
heating fuel and hydroelectric supply. That cannot be fixed with states.

The statute offers a better comparison inside Washington. Initiative 937 binds
only a *qualifying utility*, defined in RCW 19.285.030 as an electric utility
serving more than 25,000 customers in Washington, a count that "may be based
on data reported by a utility in form 861". Biennial conservation targets begin
in January 2010 (RCW 19.285.040). Washington's smaller utilities face no
mandate and share the state's climate, prices and hydro system. With many
treated and many untreated units, this is the design program evaluators use:
a comparison group of untreated units, difference in differences, and
inference by reassigning treatment.

The data is EIA Form 861, Sales to Ultimate Customers, which reports retail
sales and customer counts by utility, state and customer class from 1990. EIA
states that from 2012 roughly 1,100 small utilities file a short form, and for
those the sector split is an EIA estimate rather than reported data. The small
utilities are exactly the comparison group, so this has to be handled by rule
before any outcome is seen.

## Decision

Everything below is fixed before `data/raw/eia861/` holds a file. Only the
**design-stage fields** (utility identifier, state, year, customer counts, and
whether a utility-year is reported on the short form or as an estimate) are
read before the treated and comparison lists are frozen in `mvbaseline.config`
by a commit. Sales are read only after that commit.

**Unit.** A utility's Washington operations, identified by EIA utility number.
Multi-state utilities contribute their Washington rows only.

**Periods.** The same as ADR-0007: baseline 1990 to 2006, withheld 2007 to
2009, reporting 2010 to 2024.

**Treated.** Utilities with more than 25,000 Washington customers (all classes)
in the 2006 Form 861, the last full year before the statute took effect.

**Comparison.** Utilities with 25,000 or fewer Washington customers in every
year from 2006 to 2024. A utility that crosses the threshold later becomes a
qualifying utility with its own phase-in and is excluded from both groups.

**Panel rules.**
- A utility must report positive residential sales and customers in every
  baseline and reporting year. No imputation.
- A utility whose identifier changes, or that merges or splits, is excluded and
  listed.
- **Short-form rule.** Any utility with a reporting-year residential figure that
  EIA marks as estimated, or that is reported only on the short form, is
  excluded from both groups and listed.
- **Stopping rule.** If fewer than five comparison utilities survive these
  rules, the case is reported as infeasible and no estimate is produced.

**Outcomes.** Primary: residential sales per residential customer, MWh, in
logs. Secondary: commercial sales per commercial customer, in logs. Both are
carried through.

**Estimator.** Two-way fixed effects on the log outcome, utility and year
effects, one coefficient on treated times reporting period, utilities
unweighted. Secondary: the same weighted by baseline-mean residential
customers, and a synthetic control of the customer-weighted treated aggregate
on the comparison utilities.

**Inference.** Randomization inference: reassign treated status to the same
number of utilities drawn from all panel utilities, recompute the coefficient,
10,000 draws, fixed seed. The registered statistic is the two-way fixed effects
coefficient, one-sided in the direction of reduced use. The p-value is reported
with its floor. No standard errors.

**Checks, reported whatever they show.**
- The event study of the treated-minus-comparison gap by year, normalised to
  2006, with the randomization band.
- The baseline slope of that gap, fitted on the whole baseline and on the
  sub-windows 1990 to 2001 and 2002 to 2006, because notebook `07` showed a
  single line can hide a break.
- Placebo in time: the same estimator with the intervention backdated to 1996,
  1999 and 2002 inside the baseline. **An effect is reported as detected only
  if the registered p-value is below 0.05 and the estimate exceeds the largest
  backdated effect.**

**Notebook.** `08_utility_level_case`, following `07`, with the checklist in
`07` left unchanged until this result exists.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Keep the state-level design only | Notebook `07` already showed it cannot detect an effect of the plausible size |
| Treated status from the current customer count | Utilities grew across the period; the statute's reference point is the start |
| Keep short-form utilities with EIA's estimated split | The estimate is EIA's model, not the utility's meter, and it sits exactly where the comparison is made |
| Weight by customers as the primary | Two or three large utilities would dominate the treated group and the inference |

## Consequences

**Good:** a comparison group with the same climate, prices and hydro system,
many treated units, and the evaluation design used in utility program
evaluation. It also tests whether notebook `07`'s null was the design or the
policy.

**Bad, stated now:**
- **The comparison group is not untreated by conservation.** Many small public
  utilities buy power from the Bonneville Power Administration, which funds
  conservation for its customers whether or not a state mandate applies. The
  estimate is the mandate's effect beyond that, a net-to-gross quantity.
- Small utilities are more rural, with different heating fuels and climate
  zones east and west of the Cascades. Two-way fixed effects absorbs levels,
  not diverging trends; the pre-trend checks are the guard.
- The short-form rule may remove most small utilities, in which case the
  stopping rule applies and that is the result.

**Revisit if:** EIA's reported (not estimated) sector data for short-form
filers becomes available, or a utility-level conservation spending series can
enter as a continuous exposure.
