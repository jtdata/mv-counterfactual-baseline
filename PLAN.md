# mv-counterfactual-baseline: build plan

Track A of the portfolio. A measurement and verification study that estimates
avoided energy use from a known intervention, using counterfactual baseline
methods, on public data.

This document is the plan, not the project. It is deleted or moved to
`docs/` once the repo is scaffolded.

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

So the states that look most similar to Washington, and which any
distance-minimising algorithm will happily weight most heavily, are the states
that were also treated. The synthetic control absorbs the treatment into the
counterfactual and the estimated effect shrinks toward zero. The naive answer
is not merely noisy, it is biased in a specific and predictable direction.

The project should show this quantitatively: fit once with an unrestricted
donor pool, once with the contaminated states removed, and report both.

Minimum exclusions: OR, MT, CA, ID, and any other state hosting a primary
aluminum smelter in 2000. Consider excluding the whole WECC interconnection and
justify whichever line is drawn.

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
The centrepiece from section 2. Build the donor pool. Fit an unrestricted
synthetic control and inspect the weights, which should load on exactly the
contaminated neighbours. Quantify the bias by refitting with exclusions.
Draw the parallel to spillover and net-to-gross in programme evaluation.
Pre-register the exclusion rule and justify it from the smelter list, not from
which pool gives the nicer answer.

### 04 Difference-in-differences and the event study

**Open with the one-comparison-state DiD, because it is the argument for
everything that follows.** The instinctive move is to find the state that most
resembles Washington and difference against it. Do that, and then show what it
costs.

*Every donor, one at a time.* Compute the two-period DiD against each of the 39
donors separately and plot the distribution. Measured on the real panel, the
choice of comparator moves the answer across a **77.8 point range**: -76.3% at
one end, +1.5% at the other, median -48.5%. Equal-weighting all donors gives
-49.1%. That spread is the motivation for weighting a donor pool rather than
picking from it, and it makes the synthetic control machinery legible instead
of magical. Drop the fitted SCM estimate onto the distribution as a vertical
line: near the middle is reassuring, in the tail needs explaining.

*Match quality helps, and the bias has a direction.* The ten best-matched
donors span 28.3 points around a median of -45.5%; the ten worst span 56.8
points around -60.2%. The correlation between poor pre-fit and larger absolute
effect is 0.46, so bad comparators systematically overstate. That is a
checkable property of the method, worth stating and testing.

*The matching criterion is itself a researcher degree of freedom.* Four
defensible criteria pick four different states and four different answers:

| Criterion | Picks | Runner-up | Resulting DiD |
|---|---|---|---|
| RMSE of de-meaned log pre-trends | MA | IL | -46.6% |
| Level distance | MI | IL | -37.0% |
| Growth-rate correlation | MN | PA | -49.4% |
| Covariate distance (structure, size, trend) | KY | TN | -55.0% |

An 18 point spread from nothing but the choice of similarity metric, before
any modelling decision is made. Note which state the growth-rate criterion
selects: **Minnesota, which fell 28% in 2001 on its own account** (notebook
`01`). Its pre-treatment trend is parallel to Washington's and its post-period
behaviour is contaminated, which is precisely the failure a single comparator
cannot detect and a weighted pool with placebo inference can.

State the distinction that matters here explicitly, because the two look alike
and one is fatal: matching on **pre-treatment** outcomes is legitimate and is
what synthetic control does; screening donors on **post-treatment** outcomes is
selecting on the dependent variable and manufactures the result. Notebook `01`
makes the second half of that argument; this is where the first half lands.

*Then the conventional panel work.* Two-way fixed effects DiD across the full
pool. Test parallel trends rather than asserting them. Then an event study with
leads and lags, which dates the 2000 anticipation directly and shows whether
the effect persists or decays, and which recovers the dynamics the two-period
DiD throws away by collapsing 30 pre years and 10 post years into two means.
Cover the modern DiD critique briefly, since staggered adoption is not an issue
with one treated unit but a reader will wonder.

With one donor there is no inference worth printing: two units, no clustering.
Permutation is the only honest route, the same as for the synthetic control.

### 05 Synthetic control, done properly
Fit with multiple predictors and several pre-period outcome lags, not the
single outcome mean the original notebook used. Show pre-treatment fit as a
trajectory, not a matched scalar. Then the full inference apparatus, which was
entirely absent before: placebo in space across every donor, the RMSPE ratio
and its permutation p-value, placebo in time, leave-one-out on donor weights,
and backdating. Report pre-period RMSPE as the credibility gate.

### 06 Model comparison
The pipeline bake-off. Same event, same data, several estimators, one table.

| Method | Why include it |
|---|---|
| ASHRAE G14 regression baseline | The M&V industry default |
| Interrupted time series | Single unit, no donors needed |
| Difference-in-differences | Panel workhorse |
| Synthetic control | Abadie, Diamond and Hainmueller |
| Augmented synthetic control | Ben-Michael, Feller and Rothstein, corrects poor pre-fit |
| Synthetic DiD | Arkhangelsky and co-authors, unit and time weights |
| Bayesian structural time series | CausalImpact, gives credible intervals |
| Matrix completion | Athey and co-authors, MC-NNM |

Compare on the estimate, the uncertainty interval, the pre-period fit, and the
sensitivity to donor pool. The interesting result is unlikely to be that one
method wins. It is that the spread across methods is smaller than the spread
between contaminated and clean donor pools, which would say the donor pool
decision dominates the estimator choice. Report that whichever way it lands.

### 07 A second case, and the portable checklist
The aluminum shock is a large, obvious effect. That makes it a good teaching
case and a weak test of the method. Repeat on a genuine efficiency policy where
the effect is small and might be zero: **Initiative 937, the Energy
Independence Act**, passed November 2006, with conservation and renewable
targets binding on large utilities from 2012. This is real M&V territory,
utility conservation targets, and an honest null or near-null is a better
portfolio signal than a second dramatic finding.
Close with a portable checklist in the same style as `docs/checklist.md`.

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
