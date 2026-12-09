# ADR-0007: The design for the second case, Washington Initiative 937

- **Status:** Accepted
- **Date:** 2026-09-08
- **Deciders:** JT Moeller
- **Companion to:** [ADR-0006](0006-test-statistic-registered-before-the-second-case.md),
  which registered the test statistic. This record fixes everything else, and
  is written before any estimate for this case exists.

## Context

The smelter curtailment is a large, obvious effect. That makes it a good
teaching case and a weak test of the method: an estimator that cannot find a
45% single-year collapse is not worth discussing. Notebook `07` applies the
same machinery to a genuine efficiency policy where the effect is small and may
be zero, which is what M&V practitioners actually face.

**Initiative 937, the Energy Independence Act**, was approved by Washington
voters in November 2006. It binds electric utilities serving more than 25,000
customers. Two distinct obligations follow, and they matter separately:

- **Conservation.** By 1 January 2010 each qualifying utility had to identify
  its achievable cost-effective conservation potential for the following ten
  years, and from January 2010 set and meet biennial acquisition targets.
- **Renewables.** Eligible renewable resources reaching 3% of load by 2012, 9%
  by 2016 and 15% by 2020.

The outcome of interest here is consumption, so the binding date is the
conservation one. This ADR fixes the design against the conservation
obligation, not the renewable schedule.

The original plan (`PLAN.md` in commit `17d69c7`) described the binding date
as 2012. That is the first renewable target, not the first conservation
target, and using it would have placed two treated years inside the baseline. Corrected here from the statute and the
regulator's own summary, before any estimate was produced.

## Decision

**Treatment year: 2010.** The first year in which conservation acquisition
targets bind.

**Anticipation withheld: 2007, 2008 and 2009.** The initiative passed in
November 2006 and utilities spent the following three years identifying
conservation potential and, in many cases, acquiring it early. Those years are
neither cleanly untreated nor cleanly treated, so they enter neither period.
This is the same treatment ADR-0002 gave the year 2000 in the first case, over
a longer window because the statutory lead time was longer.

**Baseline: 1990 to 2006 inclusive**, seventeen years. The vote was in
November, so 2006 is overwhelmingly a pre-announcement year and is kept.

**Reporting period: 2010 to 2024**, fifteen years, the full extent of the
current SEDS release.

**Primary outcome: residential electricity per capita**, `ESRCB` divided by
`TPOPP`. Secondary outcome: **commercial electricity per capita**, `ESCCB`
divided by `TPOPP`. Both are carried through every result, as the repo requires.

**Donor pool: the 22 states with no energy efficiency resource standard at any
point in the reporting period.** Excluded as treated by a comparable
intervention: AK, AZ, AR, CA, CO, CT, DE, HI, IL, MD, MA, ME, MI, MN, NV, NH,
NJ, NM, NY, NC, OR, PA, RI, TX, VT, VA, WI. Structural exclusions as before:
Washington itself, the `US` aggregate, and the District of Columbia. Source for
the exclusion list is ACEEE's state EERS database.

The 22 permitted donors are AL, FL, GA, IA, ID, IN, KS, KY, LA, MO, MS, MT, ND,
NE, OH, OK, SC, SD, TN, UT, WV and WY.

## Alternatives considered

| Option | Why it was plausible | Why it was rejected |
|---|---|---|
| Treatment year 2012 | What the original plan assumed, and the first renewable target | 2012 is the renewable milestone. Conservation targets bind from January 2010, and consumption is the outcome. Using 2012 would put two treated years in the baseline |
| Treatment year 2007, the year after passage | Utilities respond to announcement, not to the binding date | Confuses anticipation with treatment. The obligation is dated and the anticipation window is withheld separately, which keeps the two distinguishable |
| Total electricity consumption as the outcome | Closest to a qualifying utility's whole retail load | Includes the industrial sector, and Washington's industrial series is still recovering from the smelter curtailment throughout this baseline. The first case's treatment would sit inside the second case's baseline |
| Residential electricity in levels rather than per capita | Conservation targets are set in absolute terms, in average megawatts | Washington's population grew faster than most donors over this period, so a level comparison would attribute population divergence to the policy. Per capita is the comparison the donors can actually support |
| A longer baseline, back to 1970 | More baseline years than donors, which notebook `03` showed matters | Buys length at the cost of relevance. Electric space heating penetration in the Pacific Northwest changed substantially through the 1970s and 1980s, so early years describe a different system |
| A shorter baseline starting in 2002 | Avoids the 2000 and 2001 Western energy crisis, which cut Washington residential per-capita use 5.5% in 2001 | Five baseline years against 22 donors would leave the weights hopelessly unidentified, which is the failure notebook `03` documented at 30 years against 39 donors |
| Keep all 49 donors and control for efficiency policy | Uses the information rather than discarding it | Requires a defensible continuous measure of programme stringency by state and year that does not exist in a form this project can verify |
| Exclude only states adopting an EERS before 2010 | The reporting period starts in 2010, so later adopters are untreated at first | Oregon from 2016 and New Hampshire and New Jersey from 2018 are treated for a third of a fifteen-year reporting window. A donor that becomes treated part way through is worse than one treated throughout, because the contamination is invisible in any single summary |

## Consequences

**Good:** the design is fixed against the statute rather than against a
convenient date, the anticipation window is explicit, and the outcome avoids
the first case's treatment sitting inside the second case's baseline. The donor
exclusion rests on a published list rather than on judgement.

**Bad, and it is the central limitation:** the no-interference assumption is in
worse shape here than in the first case. There the contamination was regional
and nameable, so excluding ten states plausibly cleaned the pool. Here roughly
half the states adopted comparable efficiency mandates over the same period,
and the 22 that did not are systematically different: they are concentrated in
the South, the Plains and the interior West, and none of them resembles
Washington's climate or its hydroelectric supply. **The donor pool is cleaner
on policy and dirtier on similarity, and the two cannot both be satisfied.**

A second consequence follows. Federal appliance and equipment standards
tightened over this period and apply everywhere, so any conservation they
caused is common to treated and control units and nets out. That is the correct
behaviour, and it means the estimand is Washington's saving *in excess of* the
national trend, not its total conservation. A reader wanting the latter number
will not find it here.

**Also bad:** the baseline contains the 2000 and 2001 Western energy crisis,
which cut Washington residential per-capita consumption 5.5% in 2001 and which
almost none of the 22 donors experienced. Pre-treatment fit will be poor around
those years. This is reported rather than trimmed away, because trimming the
baseline to improve fit after seeing it is the behaviour these ADRs exist to
prevent.

**Expect a null.** `docs/timeline.md` already commits to publishing one. With a
small effect, a donor pool chosen for policy cleanliness rather than
similarity, and 22 donors giving a smallest attainable p-value of 1/23, this
design has limited power. If it fails to reject, that is a statement about the
design's power as much as about the policy, and notebook `07` says so rather
than reporting a null as evidence of no effect.

**Revisit if:** a verifiable state-by-state, year-by-year measure of efficiency
programme spending or savings becomes available, which would allow exposure to
enter as a continuous covariate instead of a binary exclusion and would remove
the similarity-versus-cleanliness tradeoff that this ADR resolves badly in one
direction.
