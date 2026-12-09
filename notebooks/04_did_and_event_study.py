# ---
# jupyter:
#   jupytext:
#     formats: ipynb,py:percent
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.5
#   kernelspec:
#     display_name: Python 3 (ipykernel)
#     language: python
#     name: python3
# ---

# %% [markdown]
# # 04 Difference in differences and the event study
#
# **Question this notebook answers:** do the pre-trends support a panel
# estimator, and when did the effect actually start?
#
# **Consumes:** `data/processed/panel.parquet`, written by `01_data_and_traps`.
#
# **Produces:** the distribution of answers a single-comparator design can
# return, the two-way fixed effects estimate and a demonstration of what it is
# really computing, a parallel-trends test that the design fails, the
# drift-adjusted estimate that follows, and an event study with placebo bands
# that dates the effect. Charts in `reports/figures/`.
#
# **Runtime:** Under two minutes.
#
# ---
#
# Notebook `03` built Washington's counterfactual as a weighted average of
# donors and found that the weights were barely identified. This notebook
# approaches the same problem from the direction most analysts actually take,
# and most M&V comparison-group work actually uses: find a comparison unit,
# difference against it, and call the difference the effect.
#
# The instinct is sound. The trouble is that "find a comparison unit" hides
# three decisions, and each of them moves the answer more than the choice
# between difference in differences and synthetic control does.

# %%
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from mvbaseline.config import (
    ANTICIPATION_YEARS,
    OUTCOME_MSN,
    PATHS,
    REPORTING_END,
    REPORTING_START,
    SECONDARY_OUTCOME_MSN,
    TREATMENT_YEAR,
)
from mvbaseline.did import (
    did_closed_form,
    drift_adjusted_placebo,
    event_study,
    matching_scores,
    pairwise_did,
    parallel_trends_slope,
    two_way_fixed_effects,
    two_way_placebo,
)
from mvbaseline.estimators import two_way_fixed_effects_estimator
from mvbaseline.inference import (
    permutation_p_value,
    placebo_for_estimator,
    single_comparator_placebos,
    variant_row,
)
from mvbaseline.panel import baseline_years
from mvbaseline.plotting import PALETTE, set_style
from mvbaseline.results import write_results
from mvbaseline.synth import fit_synthetic_control

PATHS.ensure()
set_style()

panel = pd.read_parquet(PATHS.processed / "panel.parquet")
wide = panel[panel["msn"] == OUTCOME_MSN].pivot_table(index="year", columns="state", values="value")
total = panel[panel["msn"] == SECONDARY_OUTCOME_MSN].pivot_table(
    index="year", columns="state", values="value"
)

pre = [y for y in baseline_years() if y in wide.index]
post = [y for y in range(REPORTING_START, REPORTING_END + 1) if y in wide.index]
donors = [s for s in wide.columns if s != "WA"]

print(f"baseline {pre[0]} to {pre[-1]} ({len(pre)} years, {ANTICIPATION_YEARS} withheld)")
print(f"reporting {post[0]} to {post[-1]} ({len(post)} years)")
print(f"comparison states available: {len(donors)}")

# %% [markdown]
# ## Decision one: which state?
#
# The two-period difference in differences is the simplest counterfactual
# there is. Take Washington's change from the baseline mean to the reporting
# mean, take the comparison state's change over the same periods, and subtract.
# Whatever moved both states cancels. Whatever moved only Washington is the
# effect.
#
# It needs no model, no optimiser and no weights, which is exactly why it is
# reached for. It does need one thing: a comparison state whose change is what
# Washington's change would have been without the curtailment. That is the
# **parallel trends** assumption, and it is not testable over the reporting
# period, because the reporting period is where the counterfactual is
# unobserved.
#
# Rather than argue about which state to pick, run all 39 and look at the
# spread.

# %%
did = pairwise_did(wide, "WA", donors, pre, post)
avoided = did["avoided_percent"]

print(f"lowest  {avoided.min():5.1f}%  against {avoided.idxmin()}")
print(f"median  {avoided.median():5.1f}%")
print(f"highest {avoided.max():5.1f}%  against {avoided.idxmax()}")
print(f"range   {avoided.max() - avoided.min():5.1f} percentage points")
print(f"middle half spans {avoided.quantile(0.25):.1f}% to {avoided.quantile(0.75):.1f}%")
did.describe().round(1)

# %% [markdown]
# **The choice of comparator moves the answer across 71 percentage points.**
# Against New York, Washington avoided essentially nothing. Against Alaska, it
# avoided 72%. Both are two-period differences in differences, computed
# identically, on the same treated series, published data, no modelling
# decisions in between. The only thing that changed is which state was written
# on the other side of the subtraction.
#
# An analyst who picks one state, reports one number and shows a chart of two
# lines has made a choice worth 71 points and left no trace of it.

# %%
scm = fit_synthetic_control(wide, "WA", donors, pre, post)
twfe = two_way_fixed_effects(wide, "WA", donors, pre, post)

fig, ax = plt.subplots(figsize=(9, 5.4), constrained_layout=True)

ordered = avoided.sort_values()
positions = np.arange(len(ordered))
ax.scatter(ordered.to_numpy(), positions, s=42, color=PALETTE["donor"], zorder=2)

for label, value, colour in (
    (f"synthetic control, {scm.avoided_percent:.1f}%", scm.avoided_percent, PALETTE["synthetic"]),
    (
        f"two-way fixed effects, {twfe.avoided_percent:.1f}%",
        twfe.avoided_percent,
        PALETTE["emphasis"],
    ),
):
    ax.axvline(value, color=colour, lw=1.8, zorder=3)
    # Anchored low, where the sorted points leave the panel empty, so the
    # labels do not run across the data.
    ax.annotate(
        label,
        xy=(value, 1.5),
        xytext=(6, 0),
        textcoords="offset points",
        rotation=90,
        va="bottom",
        fontsize=9,
        color=colour,
    )

for state in (ordered.index[0], ordered.index[-1]):
    ax.annotate(
        state,
        xy=(ordered[state], list(ordered.index).index(state)),
        xytext=(0, 9),
        textcoords="offset points",
        ha="center",
        fontsize=9,
        color=PALETTE["treated"],
    )

ax.set_yticks([])
ax.set_ylabel("each of the 39 comparison states")
ax.set_xlabel("avoided energy use (%)")
ax.set_title("The same design returns anything from 1% to 72%, depending only on the comparator")
fig.savefig(PATHS.figures / "did_comparator_spread.png", dpi=200)
plt.show()

# %% [markdown]
# ## Decision two: how to choose the state
#
# The obvious answer is to choose the most similar state rather than an
# arbitrary one. That is right, and it helps, and it does not solve the
# problem, because "most similar" is itself undefined until a metric is picked.
#
# Four metrics, all of them defensible and all of them used in published
# comparison-group work. `mvbaseline.did.matching_scores` computes them
# together. Every one uses **only baseline-period information**, for reasons
# taken up below.

# %%
covariates = pd.DataFrame(
    {
        "level": wide.loc[pre].mean(),
        "trend": wide.loc[pre].apply(lambda column: np.polyfit(pre, column / column.mean(), 1)[0]),
        "industrial_share": (wide.loc[pre] / total.loc[pre]).mean(),
    }
)
scores = matching_scores(wide, "WA", donors, pre, covariates=covariates)

picks = []
for criterion in scores.columns:
    ranking = scores[criterion].sort_values()
    first, second = ranking.index[0], ranking.index[1]
    picks.append(
        {
            "criterion": criterion,
            "picks": first,
            "its answer": avoided[first],
            "runner-up": second,
            "runner-up answer": avoided[second],
            "first vs second": abs(avoided[first] - avoided[second]),
        }
    )
matching_table = pd.DataFrame(picks).set_index("criterion").round(1)
matching_table

# %% [markdown]
# Four criteria, four different states, and answers spanning 9.3 points. That
# is the expected finding and it is the smaller half of the story.
#
# **Look at the last column instead.** On covariate distance, the best-matching
# state gives 54.1% and the second-best gives 30.3%. On level distance, first
# and second place differ by 18.6 points. Within a single criterion, chosen in
# advance and applied consistently, the gap between the best match and the
# next-best match is larger than the gap between criteria.
#
# That matters because the runner-up is not a worse choice in any meaningful
# sense. Nothing in the data says Kentucky is a better comparator for
# Washington than Tennessee; one of them simply came first on a distance
# calculation. The single-comparator design converts that near-tie into a 24
# point difference in the reported effect, and reports it as a point estimate.

# %% [markdown]
# ### The distinction that matters: matching on what, exactly
#
# Two operations look almost identical and one of them is fatal.
#
# **Matching on pre-treatment outcomes is legitimate.** It uses information
# that exists before the intervention, cannot be affected by it, and is
# precisely what the synthetic control optimises in notebook `03`.
#
# **Screening donors on post-treatment outcomes is selecting on the dependent
# variable.** Choosing the comparison state whose reporting-period path makes
# the effect look right, or dropping the ones that spoil it, manufactures the
# answer and no diagnostic will reveal it. Notebook `01` showed the same trap
# from the data side, when screening donors on their own 2001 movement turned
# out to remove a national recession from the comparison group.
#
# The line is enforced in code rather than by memory: `matching_scores` takes
# `pre_years` and never sees the reporting period, and
# `tests/test_did.py::test_matching_uses_only_pre_treatment_information`
# multiplies the post-period by a hundred and asserts the scores do not move.

# %% [markdown]
# ### Better matches give smaller answers
#
# There is a checkable regularity here, and it points in the direction the
# argument needs.

# %%
ranked = scores.join(did).sort_values("log_trend_rmse")
tiers = pd.DataFrame(
    {
        "median avoided %": [
            ranked.head(10)["avoided_percent"].median(),
            ranked.tail(10)["avoided_percent"].median(),
        ],
        "spread, points": [
            ranked.head(10)["avoided_percent"].max() - ranked.head(10)["avoided_percent"].min(),
            ranked.tail(10)["avoided_percent"].max() - ranked.tail(10)["avoided_percent"].min(),
        ],
    },
    index=["10 best matched", "10 worst matched"],
).round(1)
correlation = ranked["log_trend_rmse"].corr(ranked["avoided_percent"])
print(f"correlation between poor baseline fit and a larger estimate: {correlation:.2f}")
tiers

# %% [markdown]
# Badly matched comparators systematically overstate the effect, and they
# disagree with each other more while doing it. The correlation of 0.43 between
# match quality and estimate size is not an accident of this panel: a state
# that does not track Washington before treatment will not track it after, and
# the resulting mismatch is charged to the intervention.
#
# The practical lesson is that the estimate should be read together with the
# quality of the comparison, exactly as notebook `03` insisted the synthetic
# control's estimate be read together with its pre-treatment fit.

# %% [markdown]
# ## Decision three: use all of them
#
# The standard answer to "which comparator" is to stop choosing and use them
# all, through a two-way fixed effects regression:
#
# $$\log y_{it} = \alpha_i + \lambda_t + \delta \, T_{it} + \varepsilon_{it}$$
#
# State effects absorb permanent differences in size, year effects absorb
# anything national, and $\delta$ is the treatment effect. Logs, so that
# $\delta$ reads as a proportional change and states of wildly different size
# are commensurable.
#
# `mvbaseline.did.two_way_fixed_effects` fits this with explicit dummies and
# least squares rather than calling a library, because what the regression is
# doing here deserves to be visible.

# %%
print(f"observations {twfe.n_observations}, units {twfe.n_units}")
print(f"coefficient  {twfe.coefficient:+.4f} in logs")
print(f"avoided energy use: {twfe.avoided_percent:.1f}%")

closed_form = did_closed_form(wide, "WA", donors, pre, post)
mean_pairwise = did["log_did"].mean()
pd.Series(
    {
        "two-way fixed effects, by least squares": twfe.coefficient,
        "Washington's log change minus the mean donor log change": closed_form,
        "the mean of the 39 pairwise estimates above": mean_pairwise,
    },
    name="coefficient in logs",
).round(10).to_frame()

# %% [markdown]
# **The three are the same number in every digit shown, and a test asserts it
# to nine decimal places.** With one treated
# unit and a balanced panel, the two-way fixed effects regression is not
# extracting anything the pairwise comparisons did not already contain. It is
# their unweighted average.
#
# That is worth stating plainly because the regression looks like it should be
# doing more. It has 1,600 observations and 79 fixed effects, it produces a
# coefficient and a residual standard deviation, and it carries the authority
# of a panel estimator. What it computes is the mean of the same 39 numbers
# whose 71 point spread was the previous section's complaint.
#
# Averaging is a real improvement over picking one. It is not an escape from
# the problem, and it has a cost of its own: **every donor counts equally.**
# Alaska, at a fortieth of Washington's industrial load and the source of the
# most extreme pairwise estimate in the panel, carries the same weight as
# Pennsylvania. The synthetic control's whole apparatus exists to weight
# donors by how well they track the treated unit, and this estimator discards
# that information by construction.
#
# No standard error is reported, here or anywhere in this notebook. There is
# one treated unit. A conventional standard error would describe variation
# across 39 control states, which is not the uncertainty anyone is asking
# about. Permutation is the honest route and notebook `05` runs it.

# %% [markdown]
# ### A note on the modern difference-in-differences literature
#
# A reader who has followed the last decade of econometrics will expect a
# discussion of Goodman-Bacon decompositions, Callaway and Sant'Anna, and the
# Sun and Abraham correction. Those results address **staggered adoption**,
# where units are treated at different times and already-treated units end up
# serving as controls for later-treated ones, producing negative implicit
# weights.
#
# None of that applies here. There is one treated unit and one adoption date,
# so there are no forbidden comparisons to make. The problem in this design is
# older and simpler, and the next section is about it.

# %% [markdown]
# ## The assumption, tested where it can be tested
#
# Parallel trends cannot be checked over the reporting period. It can be
# checked over the baseline period, and a design that already fails there has
# little claim on the reader.
#
# The event study computes, for every year, Washington's log outcome minus the
# unweighted donor mean, normalised to zero in 1999, the last year before the
# anticipation window. Under parallel trends the pre-1999 path is flat noise.

# %%
window = [y for y in range(1970, REPORTING_END + 1) if y in wide.index]
coefficients = event_study(wide, "WA", donors, window, reference_year=TREATMENT_YEAR - 2)
slope, r_squared = parallel_trends_slope(coefficients, pre)

print(f"pre-treatment slope: {slope * 100:+.2f} log points per year (r-squared {r_squared:.2f})")
print(f"cumulated over the {len(pre)}-year baseline: {slope * len(pre) * 100:+.1f} log points")
coefficients.loc[[1996, 1998, 1999, 2000, 2001, 2002, 2005, 2010]].to_frame().assign(
    percent=lambda frame: (np.exp(frame["coefficient"]) - 1) * 100
).round(3)

# %% [markdown]
# **Parallel trends fails, and not marginally.** Washington's industrial
# electricity drifts downward against the donor average at 0.93 log points a
# year throughout the baseline, cumulating to 28 log points over thirty years,
# with half the variation in the pre-treatment path explained by a straight
# line. Washington was already falling behind the comparison group for three
# decades before the smelters closed.
#
# The direction matters. A design that assumes no pre-existing divergence, when
# the divergence runs downward, charges thirty years of drift to the
# intervention. The two-way fixed effects estimate of 49.1% is inflated by
# construction, and the amount is calculable.

# %%
drift = slope * (np.mean(post) - np.mean(pre))
adjusted = twfe.coefficient - drift

estimates = pd.Series(
    {
        "single comparator, median of 39": avoided.median(),
        "two-way fixed effects": twfe.avoided_percent,
        "two-way fixed effects, drift adjusted": (1 - np.exp(adjusted)) * 100,
        "synthetic control (notebook 03)": scm.avoided_percent,
    },
    name="avoided energy use, %",
).round(1)
print(f"baseline midpoint {np.mean(pre):.1f}, reporting midpoint {np.mean(post):.1f}")
print(f"drift over that gap: {drift:+.4f} logs")
print(
    f"the pre-trend accounts for {twfe.avoided_percent - (1 - np.exp(adjusted)) * 100:.1f} points"
)
estimates.to_frame()

# %% [markdown]
# Removing the pre-existing drift takes the difference-in-differences estimate
# from 49.1% to **38.1%**. The synthetic control in notebook `03`, built on a
# different principle with a different donor weighting and no trend adjustment
# at all, reported **38.3%**.
#
# The agreement is worth being careful about rather than triumphant. It is not
# independent confirmation: both estimators run on the same panel, the same
# outcome, the same periods and the same 39 states. What it does show is
# **where the eleven points went**. The synthetic control never had to be
# corrected for the drift because it weights donors to reproduce Washington's
# baseline path, and a donor set that reproduces the path also reproduces its
# slope. Two-way fixed effects equal-weights every donor, inherits the drift,
# and needs the adjustment bolted on afterwards.
#
# In M&V terms this is the same distinction notebook `02` drew between routine
# and non-routine adjustments. The drift correction is an adjustment applied
# after the fact to repair a baseline the design got wrong. The synthetic
# control puts the correction in the baseline.

# %% [markdown]
# ## Does the panel estimate survive a placebo test?
#
# The 49.1% above has no standard error, and with one treated unit it should
# not have one: there is nothing to cluster on. The honest substitute is the
# one notebook `05` uses for the synthetic control. Refit the same estimator
# with each donor standing in as the treated state, Washington left out of
# every placebo's controls, and see where Washington ranks.
#
# The test statistic is fixed here, before the result is seen. For notebooks
# `00` to `06` the registered statistic is the unsigned RMSPE ratio: the
# reporting-period error over the baseline error. The coefficient itself has no
# counterfactual path to compute that ratio from, so the ratio is taken from
# the same estimator expressed as a path (`two_way_fixed_effects_estimator`,
# the version notebook `06` compares). Beside it, as diagnosis only, is the rank
# of the coefficient's own avoided energy use.
#
# One caution before the numbers. A placebo test asks whether Washington's
# answer is unusual among states run through the same procedure. It does not
# ask whether the procedure is unbiased, and the drift found above biases every
# state's estimate, not only Washington's.

# %%
coefficient_placebos = two_way_placebo(wide, "WA", donors, pre, post)
path_placebos = placebo_for_estimator(
    wide, "WA", donors, pre, post, two_way_fixed_effects_estimator
)
twfe_tests = pd.DataFrame(
    [
        {
            "statistic": label,
            "Washington's value": result.statistic,
            "rank": f"{result.rank} of {result.n_units}",
            "p-value": result.p_value,
            "smallest attainable": result.smallest_attainable,
        }
        for label, result in (
            ("RMSPE ratio (registered)", permutation_p_value(path_placebos, "rmspe_ratio")),
            (
                "avoided energy use, % (diagnosis)",
                permutation_p_value(coefficient_placebos, "avoided_percent"),
            ),
        )
    ]
).set_index("statistic")
leaders = pd.DataFrame(
    {
        "highest RMSPE ratio": path_placebos["rmspe_ratio"].nlargest(3).index,
        "its avoided %": path_placebos.loc[
            path_placebos["rmspe_ratio"].nlargest(3).index, "avoided_percent"
        ].to_numpy(),
        "highest avoided %": coefficient_placebos["avoided_percent"].nlargest(3).index,
        "avoided %": coefficient_placebos["avoided_percent"].nlargest(3).to_numpy(),
    },
    index=pd.Index([1, 2, 3], name="rank"),
)
print(twfe_tests.round(3).to_string(), end="\n\n")
leaders.round(1)

# %% [markdown]
# **The panel estimate ranks second, and the units ahead of it are the
# finding.** Washington is second of 40 on both statistics, p = 0.05 against a
# floor of 0.025, so neither test rejects at the conventional level.
#
# On the registered RMSPE ratio the state ahead is Nebraska, whose consumption
# *rose* against its counterfactual. The unsigned ratio rewards any large
# departure in either direction, the weakness notebook `05` diagnoses in full.
#
# On the coefficient's own avoided energy use the state ahead is New York, an
# untreated state that two-way fixed effects credits with 50.8% avoided energy,
# more than Washington. That is the equal weighting at work. Every state's
# counterfactual is the donor average, so a state whose industrial electricity
# fell faster than that average over the same years is credited with a large
# effect for nothing. The placebo test does catch the procedure, but only
# indirectly: it shows an untreated state beating the treated one, not that
# Washington's own number is inflated by the drift.

# %% [markdown]
# ## Placebo tests for every variant
#
# The two-way fixed effects estimate is the headline of this notebook, but it
# reported other estimates on the way: 39 single-comparator answers, the four
# that the matching criteria pick, and the drift-adjusted panel estimate. Each
# gets the same treatment here, decided before the results were seen.
#
# - **Single comparators.** For comparator `c`, Washington is compared with `c`
#   alone, and so is every other permitted state in turn, so each comparison
#   has its own placebo distribution of 39 units. The registered statistic is
#   the unsigned RMSPE ratio on each comparison's path.
# - **The drift-adjusted estimate** has no counterfactual path, so the ratio is
#   undefined for it. Its test ranks the adjusted avoided energy use of every
#   unit put through the same adjustment, which is the only test available and
#   is labelled as such.

# %%
comparator_tests = single_comparator_placebos(
    wide, "WA", donors, pre, post, two_way_fixed_effects_estimator
)
criterion_picks = matching_table["picks"]
print(
    "single comparators rejecting at 10% on the registered statistic: "
    f"{int((comparator_tests['registered p'] <= 0.10).sum())} of {len(comparator_tests)}"
)
print(
    "single comparators rejecting at 10% on avoided energy use:        "
    f"{int((comparator_tests['p on avoided %'] <= 0.10).sum())} of {len(comparator_tests)}"
)
print()
print("the four matching-criterion picks:")
print(
    comparator_tests.loc[criterion_picks.to_numpy()]
    .assign(criterion=criterion_picks.index)
    .round(3)
    .to_string(),
    end="\n\n",
)
drift_placebos = drift_adjusted_placebo(
    wide, "WA", donors, pre, post, window, reference_year=TREATMENT_YEAR - 2
)
pd.DataFrame(
    [variant_row("drift-adjusted panel estimate", drift_placebos, registered="avoided_percent")]
).set_index("variant").round(3)

# %% [markdown]
# **Which comparator still matters, now with inference attached.** On avoided
# energy use Washington ranks first against every one of the 39 comparators:
# whichever state it is set against, no other state compared with that same
# state fell as far. On the registered RMSPE ratio only 16 of the 39
# comparisons reject at the 10% level, so a single-comparator study would pass
# or fail its own placebo test depending on which state the analyst chose. The
# four matching criteria illustrate it: their picks give p-values of 0.051,
# 0.077, 0.282 and 0.051, and the growth-rate criterion's choice, Minnesota,
# is the one that fell 28% in 2001 for its own reasons. These avoided energy
# figures come from each comparison's counterfactual path, so they differ
# slightly from the log differences in the table above.
#
# **The drift-adjusted estimate ranks first.** Put through the same
# adjustment, no untreated state comes out with a larger effect than
# Washington's 38.1%, so it sits at the floor, p = 0.025. That is the only test
# available for it and it is on avoided energy use, not the registered ratio.
# It says the adjusted number is unusual among states, not that the linear
# drift behind it is the right correction.

# %% [markdown]
# ## When did it happen?
#
# The two-period estimator collapses thirty baseline years and ten reporting
# years into two means, which throws away everything about timing. The event
# study path recovers it.
#
# With one treated unit there is no standard error to draw a confidence band
# from, so the band is built by permutation: run the identical event study
# treating each of the 39 donors as if it had been treated in 2001, and take
# the 5th to 95th percentile of the resulting paths. A Washington coefficient
# inside that band is not distinguishable from what happens to an untreated
# state.

# %%
placebo = pd.DataFrame(
    {
        state: event_study(
            wide, state, [d for d in donors if d != state] + ["WA"], window, TREATMENT_YEAR - 2
        )
        for state in donors
    }
)
ranking = pd.DataFrame(
    {
        "Washington": coefficients,
        "placebo 5th": placebo.quantile(0.05, axis=1),
        "placebo 95th": placebo.quantile(0.95, axis=1),
        "rank of 40": (placebo.lt(coefficients, axis=0).sum(axis=1) + 1),
    }
)
# 1999 is omitted: every path is zero there by construction, so its rank
# carries no information.
ranking.loc[[1996, 1997, 1998, 2000, 2001, 2002, 2005, 2008, 2010]].round(3)

# %%
fig, ax = plt.subplots(figsize=(9.5, 5.4), constrained_layout=True)

ax.fill_between(
    placebo.index,
    placebo.quantile(0.05, axis=1),
    placebo.quantile(0.95, axis=1),
    color=PALETTE["donor"],
    alpha=0.45,
    label="5th to 95th percentile of 39 placebo states",
)
ax.axhline(0, color=PALETTE["reference_line"], lw=1)
ax.plot(
    coefficients.index,
    coefficients,
    color=PALETTE["treated"],
    lw=2.2,
    marker="o",
    markersize=3.5,
    label="Washington",
)

fitted = slope * np.asarray(window, dtype=float) + (
    coefficients.loc[pre].mean() - slope * np.mean(pre)
)
ax.plot(
    window,
    fitted,
    color=PALETTE["neutral"],
    lw=1.4,
    ls="--",
    label=f"fitted baseline drift, {slope * 100:.2f} log points/year",
)

ax.axvline(TREATMENT_YEAR, color=PALETTE["reference_line"], lw=1, ls=":")
ax.axvspan(
    ANTICIPATION_YEARS[0] - 0.5,
    ANTICIPATION_YEARS[0] + 0.5,
    color=PALETTE["emphasis"],
    alpha=0.15,
)
ax.annotate(
    f"{ANTICIPATION_YEARS[0]} withheld, and already\nbelow all 39 placebo states",
    xy=(ANTICIPATION_YEARS[0], float(coefficients.loc[ANTICIPATION_YEARS[0]])),
    xytext=(1990.0, -0.56),
    textcoords="data",
    ha="left",
    va="center",
    fontsize=9,
    color=PALETTE["emphasis"],
    arrowprops={
        "arrowstyle": "->",
        "color": PALETTE["emphasis"],
        "lw": 1,
        "connectionstyle": "arc3,rad=-0.15",
        "shrinkB": 5,
    },
)

ax.set_xlabel("year")
ax.set_ylabel("log gap to the donor average\n(1999 = 0)")
ax.set_title("The fall begins in the withheld year, troughs in 2002, and fades back into the band")
ax.legend(loc="lower left", fontsize=9)
fig.savefig(PATHS.figures / "did_event_study.png", dpi=200)
plt.show()

# %% [markdown]
# Four things the two-period estimate could not have told us.
#
# **The anticipation year earns its exclusion.** By 2000 Washington is already
# 12.1% below the donor average and ranks first of forty against the placebos,
# a year before the treatment year the design nominates. ADR-0002 withheld 2000
# on historical grounds, because the curtailments were negotiated and partly
# acted on during that year. Had 2000 been left in the baseline it would have
# dragged the baseline down and shrunk every estimate in this project.
#
# The rank on its own is weaker evidence than it looks, and the table says so.
# Washington also sits below the 5th placebo percentile in 1996 and 1997,
# ranking third and second of forty, four years before anything happened. So
# "outside the placebo band" is not by itself a marker of treatment here. What
# supports withholding 2000 is the combination of the rank with the documented
# history and with what comes next: 1996 and 1997 are followed by a recovery to
# zero by 1999, and 2000 is followed by a fall of 50%.
#
# **The effect is not a step.** It deepens through 2002, reaching 59.5% below
# the donor average, then recovers steadily. Reporting a single average over
# 2001 to 2010 describes none of the years well.
#
# **The recovery is real and it is not in the headline.** By 2010 Washington
# sits 27.1% below the donor average and ranks sixth of forty, which is inside
# the placebo band. Whatever is being measured has substantially decayed, and a
# reduction reported as persistent for a decade would be overstating it. In M&V
# language this is a **persistence** question, and it is one that annual data
# can answer directly.
#
# **The pre-period is not clean.** The dashed line is the fitted drift, and the
# path wanders around it by more than ten log points in the 1990s, twice
# leaving the placebo band entirely. The equal-weighted comparison group tracks
# Washington loosely at best. That is the same complaint the pairwise spread
# made, and it is the reason notebook `03`'s weighted counterfactual fits the
# baseline better than any equal-weighted average of these 39 states can.

# %% [markdown]
# ## The second outcome
#
# Both series, as everywhere in this project.

# %%
outcomes = []
for msn in (OUTCOME_MSN, SECONDARY_OUTCOME_MSN):
    matrix = panel[panel["msn"] == msn].pivot_table(index="year", columns="state", values="value")
    pairwise = pairwise_did(matrix, "WA", donors, pre, post)["avoided_percent"]
    fitted_twfe = two_way_fixed_effects(matrix, "WA", donors, pre, post)
    path = event_study(matrix, "WA", donors, window, reference_year=TREATMENT_YEAR - 2)
    outcome_slope, _ = parallel_trends_slope(path, pre)
    outcomes.append(
        {
            "outcome": msn,
            "single comparator, median": pairwise.median(),
            "single comparator, range": pairwise.max() - pairwise.min(),
            "two-way fixed effects": fitted_twfe.avoided_percent,
            "drift adjusted": (
                1 - np.exp(fitted_twfe.coefficient - outcome_slope * (np.mean(post) - np.mean(pre)))
            )
            * 100,
            "synthetic control": fit_synthetic_control(
                matrix, "WA", donors, pre, post
            ).avoided_percent,
            "pre-trend, log points/yr": outcome_slope * 100,
        }
    )
outcome_table = pd.DataFrame(outcomes).set_index("outcome").round(2)
outcome_table

# %% [markdown]
# The first three columns behave as expected. Total industrial energy has an
# even wider comparator spread, 97.5 points against 71.0, and the downward
# pre-trend is present in both series at a similar magnitude, so the drift is a
# property of Washington's industrial base rather than an artefact of the
# electricity series.
#
# **The convergence does not survive the second outcome, and that has to be
# said plainly.** On electricity the drift-adjusted panel estimate and the
# synthetic control land 0.2 points apart. On total industrial energy they land
# 12.4 points apart, at 18.9% and 31.3%, and the adjustment overshoots rather
# than closing the gap.
#
# So the agreement on `ESICB` is weaker evidence than the previous section made
# it sound. The right reading is the one that holds in both series: the
# pre-trend is real, it inflates the unadjusted panel estimate, and correcting
# for it moves the answer a long way. How far it should move is not something a
# single fitted slope can settle, because a linear drift extrapolated 21 years
# from the baseline midpoint is itself a strong assumption, and it is doing
# more work on the noisier series. Notebook `06` is where the two outcomes and
# the several estimators get compared on equal terms, and this disagreement
# belongs there rather than being smoothed over here.

# %%
fig, ax = plt.subplots(figsize=(9.5, 4.0), constrained_layout=True)

ax.axvspan(
    avoided.min(),
    avoided.max(),
    color=PALETTE["donor"],
    alpha=0.3,
    label=f"range across all 39 single comparators ({avoided.min():.0f}% to {avoided.max():.0f}%)",
)
# Shortened from the index labels so the long tick text does not squeeze the
# axes and clip the title.
labels = [
    "single comparator, median",
    "two-way fixed effects",
    "the same, drift adjusted",
    "synthetic control",
]
positions = np.arange(len(labels))[::-1]
colours = [
    PALETTE["neutral"],
    PALETTE["emphasis"],
    PALETTE["emphasis"],
    PALETTE["synthetic"],
]
ax.scatter(estimates.to_numpy(), positions, s=150, color=colours, zorder=3)
for value, position in zip(estimates.to_numpy(), positions, strict=True):
    ax.annotate(
        f"{value:.1f}%",
        xy=(value, position),
        xytext=(0, 11),
        textcoords="offset points",
        ha="center",
        fontsize=9.5,
    )
ax.set_yticks(positions)
ax.set_yticklabels(labels)
ax.set_ylim(-1.0, len(labels) - 0.4)
ax.set_xlim(-2, 78)
ax.set_xlabel("avoided energy use (%)")
ax.set_title("Removing the baseline drift closes the gap to the synthetic control")
ax.legend(loc="lower left", fontsize=9)
fig.savefig(PATHS.figures / "did_estimate_comparison.png", dpi=200)
plt.show()

# %% [markdown]
# The alternatives this notebook examined, written to `reports/results_did.json`
# so notebook `06` can rank every design lever on one measure without retyping
# a number.

# %%
written = write_results(
    "did",
    {
        "twfe_avoided_percent": twfe.avoided_percent,
        "twfe_registered_p": twfe_tests.loc["RMSPE ratio (registered)", "p-value"],
        "twfe_avoided_p": twfe_tests.loc["avoided energy use, % (diagnosis)", "p-value"],
        **{f"pairwise_{state}": value for state, value in avoided.items()},
        **{f"criterion_{row['criterion']}": row["its answer"] for row in picks},
    },
)
print(f"wrote {written.relative_to(PATHS.root).as_posix()}")

# %% [markdown]
# ---
# ## Closing
#
# **Finding:** the difference-in-differences family reports anything between 1%
# and 72% for the same event, and where it lands is decided by design choices
# that carry no diagnostic. Once the design flaw those choices hide is
# corrected, it agrees with the synthetic control on industrial electricity,
# though not on total industrial energy.
#
# Four decisions, in increasing order of how well they are usually
# documented and decreasing order of how much they matter.
#
# **Which comparator.** Running the same two-period estimator against each of
# the 39 permitted states spans 71 percentage points, from 0.9% against New
# York to 71.9% against Alaska.
#
# **How to choose it.** Four defensible similarity metrics pick four different
# states and answers spanning 9.3 points. The larger effect is inside each
# metric: on covariate distance the best and second-best matches differ by 23.8
# points, and nothing distinguishes them but the order they came out of a
# distance calculation.
#
# **Whether to average.** Two-way fixed effects across all 39 gives 49.1%, and
# it is exactly the unweighted mean of those 39 pairwise estimates, which a
# test asserts to nine decimal places. The panel regression is an averaging
# device, not a source of new information, and it weights Alaska the same as
# Pennsylvania. Put through a placebo test it ranks second of 40 (p = 0.05),
# behind New York on its own avoided energy use: an untreated state that the
# same equal weighting credits with more than Washington.
#
# **The design fails its own testable assumption.** Washington drifts downward
# against the donor average at 0.93 log points a year across the whole
# baseline, 28 log points over thirty years, with an r-squared of 0.50.
# Parallel trends does not hold, and the violation runs in the direction that
# inflates the estimate. Correcting for the drift moves the estimate from 49.1%
# to 38.1%, against the synthetic control's 38.3%.
#
# Those eleven points are not an estimator difference. Difference in
# differences and synthetic control are both comparison-group designs, and on
# the electricity series, given the same comparison group and the same
# treatment of the baseline trend, they agree. What separated them was that one
# weights donors to reproduce the treated unit's baseline path and the other
# does not.
#
# The convergence is narrower than it looks, and the second outcome is where it
# breaks: on total industrial energy the drift-adjusted panel estimate is 18.9%
# against the synthetic control's 31.3%. The finding that survives both series
# is the pre-trend and its direction, not the precise landing point of the
# correction. A linear drift extrapolated 21 years past the baseline midpoint
# is a strong assumption, and it is carrying more of the answer than it should
# have to.
#
# The event study adds what the two-period estimate cannot see. Washington is
# already 12.1% below the donor average in 2000 and ranks first of forty, which
# vindicates ADR-0002's decision to withhold that year. The effect troughs at
# 59.5% in 2002 and decays to 27.1% by 2010, by which point Washington ranks
# sixth of forty and sits inside the placebo band. Any claim that the reduction
# persisted at full size for a decade is not supported.
#
# **Next:** `05_synthetic_control` returns to the estimator from notebook `03`
# and does the full inference: placebo in space and in time, the RMSPE
# ratio and its permutation p-value, leave-one-out, and a predictor set chosen
# under its own ADR rather than the bare outcome path.
