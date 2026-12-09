# ADR-0009: A utility-level design for Initiative 937, registered before the data is fetched

- **Status:** Accepted (stage 1), before `data/raw/eia861/` held any file.
  Stage 2 is an amendment recording the feasibility results, committed before
  any sales figure is read.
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

**Two stages.** Stage 1, this record, fixes everything that does not depend
on what the data makes available: the treatment definition and threshold, the
anticipation and reporting periods, the outcomes, the estimator, the inference
and the detection rule. None of these may change after any data is read.

Stage 2 is a feasibility check that reads only **design-stage fields**: utility
identifier and name, state, year, customer counts by class, the form filed
(long or short) and any EIA estimation flag, and which utility-years exist. It
may not read, plot or summarise sales or revenue in any form, including per
customer; the loader drops those columns for this stage. Stage 2 applies the
mechanical rules marked *feasibility* below, and its results (the treated and
comparison lists, the baseline start year, the primary outcome) are written
into `mvbaseline.config` and recorded as an amendment to this record. That
commit comes before any sales figure is read. Stage 2 involves no judgement:
if a rule's result looks unwelcome, it is reported, not revised.

**Unit.** A utility's Washington operations, identified by EIA utility number.
Multi-state utilities contribute their Washington rows only.

**Periods.** As ADR-0007: withheld 2007 to 2009, reporting 2010 to 2024, and a
baseline ending in 2006. *Feasibility:* the baseline starts in the earliest
year from 1990 to 1997 from which at least five comparison utilities have
complete data under the panel rules. 1997 is the latest start allowed, keeping
at least ten baseline years; if no start up to 1997 qualifies, the case is
infeasible.

**Treated.** Utilities with more than 25,000 Washington customers (all classes)
in the 2006 Form 861. The statute took effect on 7 December 2006 and measures
utilities that qualify later against that date (RCW 19.285.040(3)), so 2006 is
its reference year.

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
- *Feasibility fallback for the short-form rule.* If that rule leaves fewer
  than five comparison utilities, the primary outcome becomes total retail
  sales per total customer, all classes, which short-form filers report
  directly; the short-form rule is then not applied, and the residential and
  commercial outcomes are dropped rather than estimated from EIA's split. The
  cost is stated now: total sales include industrial and commercial load the
  mandate targets less directly, so the estimate is noisier and diluted.
- **Stopping rule.** If fewer than five comparison utilities survive these
  rules, including the fallback, the case is reported as infeasible and no
  estimate is produced. Five is fixed and is not revisited.

**Outcomes.** Primary: residential sales per residential customer, MWh, in
logs. Secondary: commercial sales per commercial customer, in logs. Both are
carried through, unless the short-form fallback above replaces them.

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
| Fix the panel rules blind, before any data | Risks a design the data cannot support; feasibility is a property of the data, not the question |
| Explore the data freely, then set the rules | Any rule set after seeing sales is a choice made with the answer in view |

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
- The short-form rule may remove most small utilities. The fallback keeps the
  design alive at the cost of a weaker outcome, and if even that fails the
  stopping rule applies and that is the result.

**Revisit if:** EIA's reported (not estimated) sector data for short-form
filers becomes available, or a utility-level conservation spending series can
enter as a continuous exposure.

## Stage 2 amendment, 2026-12-09

Recorded before any sales or revenue figure for a Washington utility was read.
The feasibility check read only design-stage fields through
`mvbaseline.eia861.read_design_fields`, which never selects a sales or revenue
column, and `design_stage_selection` applies the rules below. The lists are
frozen in `mvbaseline.config`.

**What the files showed.** Each year's `Sales_Ult_Cust` workbook has three
header rows; the observed-or-imputed flag exists from 2006. Short-form filers
do not appear in that workbook from 2012, so the completeness rule already
removes them, including in 2019, which has no short-form list. EIA publishes
2013 and 2014, and the 2012 to 2014 short-form lists, only as `.xls`, so
`xlrd` was added as a dependency.

**Rules added, because stage 1 did not anticipate the file structure.**
Approved by JT before the lists were frozen.

- *Distribution rows only.* Rows owned by power marketers or behind-the-meter
  entities are excluded, and from 2006, when EIA splits retail choice into
  energy-only and delivery-only rows, only bundled and delivery rows count. A
  utility's customers are the sum over its remaining Washington rows.
- *Minimum size.* Utilities with fewer than 1,000 Washington customers in 2006
  are excluded. Two would otherwise have entered the comparison group with 19
  and 76 Washington customers, serving mainly Idaho, and the unweighted
  primary estimator would have given each the weight of a whole utility.

**The mergers rule was applied as registered.** It excludes Avista (treated),
Orcas Power & Light (comparison) and the City of Cashmere. Avista's listing may
concern an acquisition outside Washington; relaxing the rule after seeing the
lists would be a judgement made with them in view, so it was not relaxed.

**Result.**

| | Count | Notes |
|---|---|---|
| Treated | 16 | Puget Sound Energy (1.03 million customers in 2006) to Clallam PUD |
| Comparison | 15 | 4,000 to 20,000 Washington customers in 2006 |
| Baseline start | 1990 | The earliest allowed year already has 15 complete comparison utilities |
| Primary outcome | Residential sales per residential customer | The short-form fallback was not needed |

Excluded and listed by the selection: 17 utilities with incomplete, imputed or
short-form panel years; 9 under the 1,000-customer minimum; 3 in a mergers
file; and 2 that crossed the threshold after 2006 (Franklin PUD and the City of
Richland). Notebook `08` prints the full list with reasons.

**A disclosure.** While reading header rows to learn the layout of the 2018 and
2024 short-form and mergers files, two data rows of each were printed. They
showed the short-form totals of two Alaskan utilities. No Washington figure was
displayed, and Alaska is outside this design. Those files were read one header
row at a time from then on.
