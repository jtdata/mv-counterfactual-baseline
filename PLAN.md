# mv-counterfactual-baseline: build plan

Track A of the portfolio. A measurement and verification study that estimates
avoided energy use from a known intervention, using counterfactual baseline
methods, on public data.

This document is the plan, not the project. It is deleted or moved to
`docs/` once the repo is scaffolded.

> **Framing note, 2026-12-07.** Section 3 below calls this "Option C at economy
> scale". That understates how far the setting is from usual M&V practice: a
> state rather than a facility, annual data, a curtailment rather than an
> efficiency measure, no weather model, and a comparison-group counterfactual.
> The README section "How this fits M&V, and where it does not" now states the
> fit and its limits, and supersedes the framing here. The plan is otherwise
> left as written.

---

## 1. The event: 2001, not 1999

The recollection was close but the date is wrong, and the correction improves
the project. There was no Washington aluminum shutdown in 1999. The collapse
came with the 2000 and 2001 Western energy crisis, and the data is unambiguous.

Washington industrial electricity consumption, EIA SEDS series `ESICB`,
billion Btu:

| Year | Value | Change |
|---|---|---|
| 1998 | 128,347 | +10.8% |
| 1999 | 134,770 | +5.0% |
| 2000 | 120,818 | -10.4% |
| 2001 | 65,984 | **-45.4%** |
| 2002 | 53,881 | -18.3% |

The 2001 fall of 45.4% is the largest single-year drop in the entire 1960 to
2022 series. The next largest is 1982 at -18.7%. 1999, the remembered date, is
a 5% **increase**.

**What happened.** Pacific Northwest aluminum smelters drew about 3,150 average
megawatts at full capacity, supplied by the Bonneville Power Administration as
directly served industrial customers. Wholesale prices rose by a factor of 8
between April and December 2000. In December 2000 Kaiser Aluminum announced it
would idle its Mead smelter near Spokane and resell its power, expecting about
$52 million from BPA. Mead was curtailed from January 2001. By summer 2001 all
ten regional smelters were shut or running intermittently, and BPA had cut
supply to the smelters to roughly 40% of demand, about 1,425 megawatts.

**Why this counts as policy driven.** The price spike was a market event, but
the mechanism that idled the smelters was administrative: BPA's 1996 rate case
cutting the industrial allocation to about 60%, the 2000 and 2001 buyback of
power from smelters, and the five-year contracts effective 1 October 2001. The
treatment is a federal power marketing agency deciding to pay industrial
customers not to consume. That is a defensible, datable intervention.

**Treatment date.** Use 2001 as the first treated year, and treat 2000 as an
anticipation year excluded from the pre-period. The -10.4% in 2000 is real
partial curtailment, so leaving it in the baseline biases the counterfactual
downward and understates the effect. Test 2000 and 2001 as alternative dates.

## 2. The methodological centrepiece: the donor pool is contaminated

This is the argument that makes the project worth reading, and it is the
direct analogue of what `why-random-splits-lie` does for random splits.

Synthetic control assumes no interference between units, the stable unit
treatment value assumption. Here that assumption fails badly and invisibly.
The Western energy crisis hit California, Oregon, Washington and Montana
together. Columbia Falls Aluminum in Montana and the Oregon smelters at
Troutdale and The Dalles curtailed in the same months as the Washington plants.

So the states that look most similar to Washington are the states that were
also treated. Where the algorithm weights them, the synthetic control absorbs
the treatment into its own counterfactual and the estimated effect shrinks
toward zero.

Minimum exclusions: OR, MT, CA, ID, and any other state hosting a primary
aluminum smelter in 2000. Consider excluding the whole WECC interconnection and
justify whichever line is drawn. Settled in ADR-0003 before any estimate
existed.

**Measured in notebook `03`, and it did not land where this section predicted.**
Recorded here so the plan and the result do not diverge:

- Under the registered level-matching specification the optimiser does **not**
  reach for the contaminated neighbours. Oregon, Montana and Idaho take zero
  weight even when offered. Returned to the pool one at a time, nine of the ten
  excluded states improve baseline fit by nothing measurable. They are
  redundant, not attractive, because 39 donors fitted on 30 annual observations
  already span what they would add.
- The tempting explanation, that the simplex constraint rules out states far
  below Washington's level, is wrong. Maryland is Oregon's size and carries the
  second largest weight. Small donors get paired with large ones.
- The full exclusion is worth 1.7 points on `ESICB`, all of it California.
- Index each state to its own baseline mean and the rule binds hard: the
  excluded states take 41% of the counterfactual, Montana the largest single
  share, and the exclusion is worth 4.3 points on `ESICB` and 15.2 on `TEICB`.
  The contamination risk travels through the choice of matching metric.
- Montana lost 48.7% of its industrial electricity in 2001 against Washington's
  45.4%. On this outcome it is more treated than the treated unit.
- The rule missed Minnesota, down 28.0% in 2001 for unrelated reasons, sitting
  in the permitted pool with 19% of the weight and biasing the estimate toward
  zero. Not excluded after the fact, because that would forfeit the point of
  pre-registering.
- The contaminated pool fits the baseline period better under both metrics, as
  ADR-0003 warned.

**The larger finding was not planned at all.** With more donors than baseline
years the weights are not identified. Removing Maryland costs 2.1% of baseline
fit and moves the headline 8.5 points; the leave-one-out range spans nearly
twelve points. That is wider than any donor-pool decision. It is the strongest
argument in the project for placebo inference, and it reframes the
centrepiece: the donor pool matters, but through non-identification at least as
much as through spillover.

## 3. Frame the whole thing as M&V, because that is the differentiator

Plenty of people can run a synthetic control. Almost nobody frames it in the
vocabulary an energy engineer or a utility programme evaluator actually uses.
That mapping is the value.

**IPMVP options.** The International Performance Measurement and Verification
Protocol defines four. Option A, retrofit isolation with key parameter
measurement. Option B, retrofit isolation with all parameters measured.
Option C, whole facility, using utility meter or billing data. Option D,
calibrated simulation. This study is **Option C at economy scale**: the state
is the facility, SEDS is the utility bill, and the synthetic control is the
adjusted baseline.

**Terminology to use throughout, correctly.**

- *Baseline period*, *reporting period*, and the *adjustment period* between.
- *Adjusted baseline*, which is exactly what a counterfactual is. Say so once,
  explicitly, because it is the sentence that connects the two audiences.
- *Avoided energy use* (measured against the adjusted baseline in the reporting
  period) versus *normalised savings* (both periods adjusted to fixed
  conditions). This study estimates avoided energy use.
- *Routine adjustments* for factors expected to change, principally weather.
  *Non-routine adjustments* for changes in static factors. A smelter closing is
  the textbook non-routine event, which is the joke at the heart of the project:
  the thing M&V treats as a nuisance to adjust away is here the treatment.
- *Static factors*: floor area, occupancy, production level, equipment
  inventory. At state level, industrial structure.
- ASHRAE Guideline 14 baseline acceptance statistics: CV(RMSE) and NMBE, plus
  fractional savings uncertainty from Annex B. Report these for the regression
  baselines so an M&V reader can judge them by their own standard.
- *Deemed* versus *measured* savings.
- *Persistence* of savings. The aluminum load never returned, so persistence is
  total, which is unusual and worth noting.
- *Free ridership*, *spillover* and *net-to-gross* from programme evaluation.
  Spillover in evaluation is the same failure as interference in causal
  inference. Making that equivalence explicit is a genuinely original bridge and
  ties directly to section 2.
- Modern practice: *normalised metered energy consumption* (NMEC), the CalTRACK
  methods and the OpenEEmeter implementation, and *M&V 2.0* for AMI-interval
  approaches. Position this project as the annual, whole-economy cousin.

## 4. Notebooks: eight, matching the proven structure

The churn project's eight-notebook arc worked. Same shape here. If it needs to
be shorter, merge 04 into 05 and 07 becomes 06.

### 00 Problem definition and the M&V frame
The intervention, the dates, the timeline diagram: baseline period, treatment,
reporting period. Map the study onto IPMVP Option C explicitly. State the
estimand in words before any code: avoided industrial electricity use in
Washington, 2001 to 2010, against an adjusted baseline. Define what would
falsify the result.

### 01 Data and the traps in SEDS
Load EIA SEDS. Document the MSN code scheme. **Demonstrate the double-counting
trap**: summing every code ending in `ICB` gives 2,276,201 billion Btu for
Washington in 2000 against a published `TEICB` total of 546,496, a factor of
4.17. The original notebook did exactly this. Use published totals.
Cover the data status flags, since SEDS is partly modelled rather than metered,
which matters for an M&V audience trained to ask where a number came from.
Choose the outcome and justify it: industrial electricity `ESICB` falls 45.4%
in 2001, total industrial energy `TEICB` falls 22.5%. Electricity is the
smelter-linked series. Carry both, lead with one.
Bring in weather (NOAA nCLIMDIV heating and cooling degree days by state),
BEA state GDP by industry, and BLS manufacturing employment as predictors.

### 02 The naive baselines, wrong on purpose
Two strawmen: a pre versus post difference in means, and an ASHRAE
Guideline 14 style regression baseline fitted on the baseline period and
projected into the reporting period. Report CV(RMSE) and NMBE so each is
judged on M&V's own terms.

The finding, measured on the real panel, is sharper than "single-unit
baselines are noisy". Washington's trend baseline achieves **CV(RMSE) of
8.8%, comfortably inside Guideline 14's 15% guidance**, and reports 49.1%
avoided energy. It passes.

Then run the identical procedure on all 39 untreated donors, where the true
effect is zero by construction. It reports a **median of 12.5% avoided energy**
for states where nothing happened, more than 20% for nine of them, and **34 of
the 39 baselines also pass CV(RMSE) below 15%**.

That is the point of the notebook, and it is a genuine result for an M&V
audience rather than a strawman: **Guideline 14's fit statistics validate the
baseline model's fit to the baseline period. They say nothing about whether
the savings estimate is unbiased.** A trend fitted through 1970 to 1999 keeps
extrapolating growth into a decade when US industrial electricity was
declining, so the projection over-predicts and the gap is booked as savings.
Washington sits at the 100th percentile of that distribution, which is
reassuring about the direction, and does not rescue the method.

### 03 The donor pool and the spillover problem
**Written. See section 2 for what it found, which is not what was planned.**

As built: state the no-interference assumption and map it onto spillover, free
ridership and net-to-gross in programme evaluation. Demonstrate the failure on
a three-unit toy panel where the contaminated pool reports zero effect on a
perfect baseline fit. Fit the first real synthetic control on the registered
pool. Compare three pools under level matching, then repeat under scale-free
matching, and report that the rule is nearly free under one and worth four
points under the other. Measure the marginal value of each excluded state to
show the near neighbours are redundant rather than attractive. Establish
non-identification from the donor-to-year ratio and the leave-one-out spread.
Carry both outcome series. Reconcile against notebook `02`'s engineering
non-routine adjustment.

Figures: the treated-versus-synthetic path with the gap panel, the
fit-cost-versus-answer-shift scatter, and the level-versus-scale-free bias
comparison.

### 04 Difference-in-differences and the event study
**Written. The numbers below are the computed ones and supersede the estimates
this section previously carried, which came from an ad-hoc pass before the
`mvbaseline.did` module existed.**

*Every donor, one at a time.* The two-period DiD against each of the 39
permitted donors separately spans **71.0 points**: 0.9% against New York,
71.9% against Alaska, median 47.7%, middle half 37.9% to 55.5%. The synthetic
control's 38.3% sits at the 26th percentile, so 29 of 39 single comparators
report a larger effect than the weighted counterfactual does.

*The matching criterion is a researcher degree of freedom.* Four defensible
criteria pick four different states:

| Criterion | Picks | Its answer | Runner-up | Runner-up answer |
|---|---|---|---|---|
| RMSE of de-meaned log pre-trends | MA | 47.7% | IL | 47.1% |
| Level distance | IN | 55.5% | MI | 37.0% |
| Growth-rate correlation | MN | 46.2% | WV | 45.9% |
| Covariate distance (level, trend, industrial share) | KY | 54.1% | TN | 30.3% |

A 9.3 point spread across criteria, which is the expected finding and the
smaller half. **The within-criterion gap is larger:** on covariate distance the
best and second-best matches differ by 23.8 points, and on level distance by
18.6. Nothing distinguishes Kentucky from Tennessee as a comparator except the
order they came out of a distance calculation.

Note that the growth-rate criterion selects **Minnesota, which fell 28% in 2001
on its own account** (notebook `01`), and which notebook `03` found carrying
19% of the synthetic control's weight. A single comparator cannot detect that;
a weighted pool with placebo inference can.

*Match quality helps, with a direction.* The 10 best-matched donors have a
median of 45.7% and span 27.1 points; the 10 worst have a median of 57.8% and
span 39.1. The correlation between poor baseline fit and a larger estimate is
0.43, so badly matched comparators systematically overstate.

*State the distinction explicitly.* Matching on **pre-treatment** outcomes is
legitimate and is what synthetic control does. Screening donors on
**post-treatment** outcomes is selecting on the dependent variable. Enforced in
code: `matching_scores` never receives the reporting period, and a test
multiplies the post-period by a hundred and asserts the scores do not move.

*Then the panel work, and what it turns out to be.* Two-way fixed effects on
log outcome across all 39 gives **49.1%**, and it is *exactly* the unweighted
mean of the 39 pairwise estimates, identical to ten decimal places, which
`tests/test_did.py` asserts. The regression is an averaging device, not a
source of new information, and it weights Alaska the same as Pennsylvania.
Fitted with explicit dummies and `lstsq` rather than a library, so the
mechanism is visible; no new dependency.

*The design fails its own testable assumption.* Washington drifts downward
against the donor average at **0.93 log points a year** across the whole
baseline, cumulating to 28 log points over thirty years, r-squared 0.50.
Parallel trends does not hold and the violation inflates the estimate.
Removing the drift moves the panel estimate from 49.1% to **38.1%**, against
the synthetic control's 38.3%.

**Do not oversell that convergence.** It holds on `ESICB` and breaks on
`TEICB`, where the drift-adjusted estimate is 18.9% against the synthetic
control's 31.3%, a 12.4 point disagreement in which the adjustment overshoots.
A linear drift extrapolated 21 years from the baseline midpoint is a strong
assumption and it is doing more work on the noisier series. What survives both
outcomes is the pre-trend and its direction, not the landing point.

*The event study, with permutation bands.* Per-year log gap to the donor
average, normalised to 1999, with the identical study run treating each of the
39 donors as if treated to give a 5th to 95th percentile band. Findings:

- 2000 is already 12.1% down and ranks first of forty, vindicating ADR-0002.
  But Washington also leaves the band in 1996 and 1997, ranking third and
  second, so band exit alone is not a marker of treatment. The case for
  withholding 2000 rests on the rank plus the documented history plus what
  follows it.
- The effect is not a step. It troughs at 59.5% below the donor average in
  2002, then recovers.
- By 2010 the gap is 27.1% and the rank is sixth of forty, back inside the
  band. The saving decayed substantially, which is a **persistence** finding
  and annual data can speak to it directly.

*Modern DiD literature.* Goodman-Bacon, Callaway and Sant'Anna, and Sun and
Abraham all address staggered adoption. With one treated unit and one adoption
date there are no forbidden comparisons, so none of it applies. Say so briefly
and move on.

No standard errors anywhere. One treated unit means there is nothing to cluster
on, and permutation is the only honest route.

### 05 Synthetic control, with the inference
**Written. Both of this section's proposals were tried; one failed and the
other returned a null. Recorded here so the plan and the result do not
diverge.**

*The elaborated specification was rejected.* ADR-0005 registered a predictor
set built entirely from the existing SEDS extract: three baseline sub-period
means of the outcome plus seven structural characteristics. Real state GDP is
excluded because SEDS carries it only from 1997, two years of a thirty-year
baseline, and splicing the pre-1997 SIC-based vintage would put a
classification break a few years before the intervention.

Fitting `V` as a nested problem, inner NNLS on the simplex and outer
Nelder-Mead on a softmax parameterisation, produced:

| Check | Outcome path (notebook 03) | Predictors with fitted `V` |
|---|---|---|
| Pre-RMSPE | 6.85% of level | 8.01%, never better at any budget |
| Avoided energy use | 38.3% | 35.7% to 45.5% across search budgets |
| Predictor balance | not applicable | `V` = 1.0 on one predictor; electro-intensity off by 2.08 SD, population 1.21, coal share 0.95 |
| Which predictor `V` picks | not applicable | 1970s lag at 4 restarts, 1980s lag at 12, industrial share at 30 |
| Largest donor | Pennsylvania 0.28 | Maine 0.28 |

The estimate is a function of the search budget, so the outcome-path
specification from notebook `03` is retained as the headline. ADR-0005 stands
as a record of what was tried rather than being deleted or tuned until it won.
The one reassurance is that the best-fitting runs come closest to 38%.

*The registered test does not reject.* `CLAUDE.md` nominates the RMSPE ratio.
Washington ranks **11th of 40**, p = 0.275. Two diagnosable reasons:

- The ratio is two-sided. Six of the ten units ahead of Washington are there
  because consumption **rose** against their synthetic control. Massachusetts
  has the largest ratio in the panel at 23.2 on minus 25% avoided energy.
- The ratio divides by baseline fit, and Washington's fit ranks 26th of 40 at
  6.85% of level. It is penalised for being a state the method finds hard to
  track, which notebook `03` had already established.

The credibility filter has no bite for the same reason: it keeps units within
a multiple of *Washington's* error, and that error is large, so the tightest
rung drops two states and the rank does not move.

*The p-value spans 0.025 to 0.275 across four defensible statistics*, with the
registered one least favourable. On avoided energy use Washington is 1st of 40,
the floor with 39 donors. These are reported as diagnosis only; promoting one
after seeing the answers would be statistic-shopping. **The real finding is
that the pre-registration was incomplete.** Three ADRs locked the treatment
year, the donor pool and the outcome, and nobody registered the test statistic,
which moves the p-value by an order of magnitude. The statistic for notebook
`07` must be registered before that data is touched.

*Placebo in time establishes a noise floor.* Backdating the intervention to
1985, 1988, 1991 and 1994 manufactures apparent effects from minus 7% to plus
13% in windows where nothing happened. So 38% is roughly three times the noise
this design generates on quiet periods, which is the clearest positive evidence
in the notebook. It also puts notebook `04`'s drift-adjusted total-energy
estimate of 18.9% uncomfortably close to the floor.

*Both outcomes.* `TEICB` is weaker throughout: 31.3% avoided, ratio 3.71, rank
14 of 40 on the registered statistic (p = 0.350), rank 4 on avoided energy use.

*What actually supports the effect* is not the permutation test. It is the
backdating floor, Washington having the largest avoided energy use of all forty
units, and the engineering non-routine adjustment from notebook `02`
accounting for 71% to 93% of the measured gap using no counterfactual at all.
The firmest number in a project about counterfactual estimation came from a
capacity list and a conversion factor.

### 06 Model comparison
**Written. The prediction in this section was tested and refuted; the measured
results below replace it.**

All eight methods were implemented in `mvbaseline.estimators` behind one
interface rather than pulled from five packages, so the comparison is not
confounded by libraries disagreeing about periods, scaling and defaults. No new
dependency was added.

*There are seven distinct estimators, not eight.* Interrupted time series with
a level and a slope shift is **algebraically identical** to the ASHRAE
Guideline 14 trend baseline: the segmented fit lets the reporting period have
its own line, so the pre-period coefficients come from pre-period data alone.
They agree to six decimal places and a test now asserts it, so the agreement
cannot be read as corroboration.

*The spread is one axis, not seven opinions.* At the registered design the
seven span 15.2 points, and the correlation between baseline fit and reported
effect is **0.78**. Methods that fit donor weights to the baseline average
36.4%; methods that do not average 48.9%. That 12.5 point gap is most of the
15.2. It is notebook `04`'s pre-trend finding reappearing at the estimator
level, so averaging across these methods would average across a known bias.

| Estimator | Avoided % | Baseline fit % |
|---|---|---|
| ASHRAE G14 baseline = interrupted time series | 49.1 | 8.52 |
| Two-way fixed effects | 48.7 | 10.97 |
| Structural time series | 44.9 | 7.73 |
| Synthetic diff in diff | 43.7 | 8.69 |
| Synthetic control | 38.3 | 6.85 |
| Augmented synthetic control | 37.2 | 5.89 |
| Matrix completion | 33.9 | 6.93 |

*The variance decomposition of the 48-cell grid* (8 estimators x 6 designs):
estimator explains **21.3%**, design explains **27.9%**, interaction and
residual **50.9%**. The interaction dominating both is the uncomfortable
result: no estimator is uniformly robust to design and no design makes the
estimator safe. Matrix completion swings 50 points across designs, the trend
baseline 24.5. A sensitivity analysis varying only the estimator understates
the uncertainty by about half.

*Every design lever measured anywhere in the project, ranked:*

| Lever | Points |
|---|---|
| Which single comparator, if using DiD (nb 04) | 71.0 |
| Matching criterion, best vs runner-up (nb 04) | 23.8 |
| Reporting period end, 2005 vs 2015 | 15.5 |
| Which estimator, at the registered design | 15.2 |
| Leave one donor out (nb 03) | 11.6 |
| Outcome series, ESICB vs TEICB | 8.8 |
| Scale-free vs level matching (nb 03) | 4.8 |
| Dropping the top-weighted donor | 2.9 |
| Donor pool exclusion rule, ADR-0003 | 2.1 |

**This section predicted that the donor pool decision would dominate the
estimator choice. It does not.** The donor pool exclusion rule is the
*smallest* lever measured. The broader claim survives in a different form:
three design decisions beat the estimator, and the two largest, which
comparison state to use and where to end the reporting period, are routinely
left unrecorded in a methods section.

*An external bound discriminates.* Two of the seven distinct methods, the trend
baseline and two-way fixed effects, imply an annual saving of 109% to 111% of
the deemed load of every smelter Washington shut. That is impossible however
the estimate was produced, and it rejects the top of the range. They are the
same methods the fit-versus-effect relationship flags, reached by an argument
sharing none of its assumptions.

*Where it breaks.* Matrix completion reports 67% on the secondary outcome
against 21% to 36% for everything else, on the **best** baseline fit in that
column. It is the only method here with no convexity constraint, so it can
extrapolate outside the donor range, and the fit statistic gives no warning.
Fourth time in this project that a fit statistic has pointed the wrong way.

### 07 A second case, and the portable checklist
**Written, and it is a null. Registered in ADR-0007 (design) and ADR-0006
(test statistic), both before the data was opened.**

*This section had the binding date wrong.* It said conservation and renewable
targets bind "from 2012". 2012 is the first **renewable** milestone.
Conservation acquisition targets bind from **1 January 2010**, and since the
outcome is consumption that is the treatment year. Using 2012 would have placed
two treated years inside the baseline, the same class of error the first case
had to correct when it started from 1999 instead of 2001.

*Registered design.* Treatment 2010; 2007 to 2009 withheld as anticipation
(passed November 2006); baseline 1990 to 2006 (17 years); reporting 2010 to
2024 (15 years). Primary outcome residential electricity per capita, secondary
commercial, both `ESRCB`/`ESCCB` over `TPOPP`. Total or industrial electricity
was rejected because Washington's industrial series is still recovering from
the first case's treatment across this whole baseline.

*Donor pool: 22 states with no efficiency resource standard at any point in the
reporting period*, excluding 27 that adopted one, from ACEEE's database. This is
the design's central weakness and ADR-0007 says so: the pool is cleaner on
policy and dirtier on similarity, and both cannot be had. The 22 are
concentrated in the South, the Plains and the interior West.

*Result: no detectable effect, on either outcome.*

| | Residential | Commercial |
|---|---|---|
| Synthetic control | +3.4% | +5.0% |
| Signed RMSPE ratio (registered primary) | rank 7/23, p = 0.304 | rank 9/23, p = 0.391 |
| Largest effect backdating invents | 5.4% | 14.3% |

**The measured effect is smaller than the design's own noise floor.** The first
case passed the same check with 38% against a 13% floor, roughly three times
the noise. Here the estimate is below it, so the conclusion is not that the
effect is small but that this design could not have detected an effect of the
size I-937 plausibly produced. All four registered statistics agree; the
closest any comes to significance is 0.217 against a floor of 0.043.

*The methodological result is a forty point range straddling zero.* Two-way
fixed effects says 19% saved, the synthetic control 3%, and extrapolating the
baseline trend 21% **added**. What separates them is Washington's convergence
toward its donor pool: 31% above the donor mean in 1990, crossing below in
2002.

**And the convergence had already stopped inside the baseline.** Fitted by
sub-window: 1990 to 2001 gives -2.09 log points a year (r-squared 0.94), 2002
to 2009 gives +0.03 (r-squared 0.00). The single line through the whole
baseline has an r-squared of 0.96 and is an artefact of drawing one line
through two regimes, so the drift-adjusted estimate extrapolates a trend the
data had abandoned. The only feature that could be the policy is a single 11.6
log point step into 2010 that rebounds 5.5 the next year and then moves 0.10 a
year for fourteen years. Biennial conservation targets compound; a
non-compounding step is not a finding.

*The estimate rests on Idaho*, at 90% of the counterfactual, and Idaho is also
the most conservative of the 22 possible single comparators (3.6% against a
median of 19.6%). All 22 report a saving, from 3.6% to 27.4%, which is what a
convergence pre-trend produces.

*Closes with the portable checklist*, fifteen items in three phases, every one
of which earned its place by going wrong somewhere in this repo.

## 5. Candidate alternative or additional events

If a second case other than I-937 is preferred:

| Event | Date | Notes |
|---|---|---|
| Energy Independence Act, I-937 | Passed 2006, binding 2012 | Recommended. Real conservation mandate, small effect, honest test |
| Clean Buildings Act, HB 1257 | 2019 | Building performance standards. Too recent, and COVID contaminates 2020 |
| Clean Energy Transformation Act, SB 5116 | 2019 | Supply side, coal free by 2025. Affects generation mix, not consumption |
| Centralia coal phase-out, TransAlta | Agreed 2011, units 2020 and 2025 | Generation, not demand. Wrong side of the meter for M&V |
| 2008 to 2009 recession | 2008 | Useful as a placebo, not as a treatment |

## 6. Known hazards, each a section rather than a footnote

1. **Spillover into the donor pool.** Section 2. The main event.
2. **Anticipation.** 2000 is already partially treated at -10.4%.
3. **Double counting SEDS components.** Verified at 4.17x.
4. **Outcome definition** changes the headline from -45% to -22%.
5. **SEDS is partly modelled**, not metered. Say so.
6. **Concurrent recession.** 2001 was a national recession. The donor pool
   handles it only if the donors experienced it comparably.
7. **One treated unit** means conventional standard errors do not apply.
   Permutation inference, not a t-test. The original notebook reported an
   `att` and an `se` and invited exactly this mistake.

## 7. Reuse from the churn project

Copy `docs/standards/` across unchanged, per the portfolio README, and record
any divergence as an ADR. The validation standard transfers almost verbatim:
baseline period versus reporting period is the same discipline as feature
window versus label window, and the anticipation problem is the same shape as
the gap. `make.ps1`, the jupytext pairing, nbstripout, the ADR template and
`scripts/build_site.py` all carry over as they are.

New dependencies to expect: a synthetic control implementation, a DiD or event
study helper, and a Bayesian structural time series package. Justify each
against the no-new-dependency rule, and prefer implementing the simpler
estimators directly so the notebook shows the mechanism.

## 8. References

Policy and history:

- Northwest Power and Conservation Council, Aluminum industry history.
  https://www.nwcouncil.org/history/Aluminum/
- Northwest Power and Conservation Council, Energy crisis of 2000 and 2001.
  https://www.nwcouncil.org/history/EnergyCrisis/
- Northwest Power and Conservation Council, Forecasting Electricity Demand of
  Aluminum Plants, 2002. https://www.nwcouncil.org/sites/default/files/2002_20.pdf
- FERC, chronology of the 2000 and 2001 Western energy crisis.
  https://www.ferc.gov/sites/default/files/2020-05/chronology-glance.pdf
- Congressional Budget Office, Causes and Lessons of the California Electricity
  Crisis, 2001.
  https://www.cbo.gov/sites/default/files/107th-congress-2001-2002/reports/californiaenergy.pdf
- UPI, Kaiser to idle smelter and sell its high-priced electricity, 10 December
  2000.
  https://www.upi.com/Archives/2000/12/10/Kaiser-to-idle-smelter-and-sell-its-high-priced-electricity/5025976424400/
- Oregon Capital Chronicle, Demolition of last Northwest aluminum smelter,
  2026.
  https://oregoncapitalchronicle.com/2026/03/14/demolition-of-last-northwest-aluminum-smelter-signals-end-of-an-industrial-era/

Method:

- Abadie, Diamond and Hainmueller, Synthetic Control Methods for Comparative
  Case Studies, JASA 2010. Abadie, Using Synthetic Controls, JEL 2021.
- Ben-Michael, Feller and Rothstein, The Augmented Synthetic Control Method.
- Arkhangelsky, Athey, Hirshberg, Imbens and Wager, Synthetic
  Difference-in-Differences, AER 2021.
- Brodersen and co-authors, Inferring causal impact using Bayesian structural
  time series models, 2015.
- Athey, Bayati, Doudchenko, Imbens and Khosravi, Matrix Completion Methods for
  Causal Panel Data Models.

M&V standards to cite by name:

- IPMVP Core Concepts, Efficiency Valuation Organization.
- ASHRAE Guideline 14, Measurement of Energy, Demand and Water Savings.
- CalTRACK methods and the OpenEEmeter implementation, for NMEC.
- Uniform Methods Project, US Department of Energy, for programme evaluation
  protocols.

Data:

- EIA State Energy Data System, already downloaded.
- NOAA NCEI nCLIMDIV, state heating and cooling degree days.
- BEA regional GDP by state and industry.
- BLS Current Employment Statistics, state manufacturing employment.
- EIA Form 861, utility level sales, as a cross-check on SEDS.
