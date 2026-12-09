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
# # 02 The naive baselines, wrong on purpose
#
# **Question this notebook answers:** What do the standard single-unit M&V
# methods report, and why can they not be trusted here?
#
# **Consumes:** `data/processed/panel.parquet`, written by `01_data_and_traps`.
#
# **Produces:** Two deliberately flawed estimates of avoided energy use, the
# ASHRAE Guideline 14 fit statistics that fail to catch either of them, the
# placebo distribution that shows why, a test of whether a routine adjustment
# repairs them, and the bottom-up engineering non-routine adjustment that every
# later estimate has to be reconciled against. Charts in `reports/figures/`.
#
# **Runtime:** Under a minute.
#
# ---
#
# Given a facility, a date, and a stack of bills, the standard M&V toolkit
# offers two moves. Compare the periods. Or fit a baseline model to the
# pre-period, project it forward, and call the gap savings. IPMVP Option C is
# built on the second.
#
# Both are applied here, faithfully, using only Washington's own history. The
# point is not that they give wrong numbers. It is that **they give plausible
# numbers, pass their own acceptance criteria, and offer no way to tell.**
#
# A note on sign. Throughout this project, avoided energy use is positive when
# less energy was consumed than the baseline predicted. That matches IPMVP
# usage, where savings are a positive quantity.

# %%
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from mvbaseline.baselines import (
    CV_RMSE_GUIDANCE_MONTHLY,
    NMBE_GUIDANCE_MONTHLY,
    prepost_difference,
    trend_baseline,
)
from mvbaseline.config import (
    ACTIVITY_PROXY_MSN,
    OUTCOME_MSN,
    PATHS,
    REPORTING_END,
    REPORTING_START,
    SECONDARY_OUTCOME_MSN,
    TREATMENT_YEAR,
)
from mvbaseline.engineering import (
    SPECIFIC_ENERGY_KWH_PER_TONNE,
    WASHINGTON_SMELTERS,
    engineering_nra,
)
from mvbaseline.panel import baseline_years
from mvbaseline.plotting import PALETTE, set_style
from mvbaseline.results import write_results

PATHS.ensure()
set_style()

panel = pd.read_parquet(PATHS.processed / "panel.parquet")
wide = panel[panel["msn"] == OUTCOME_MSN].pivot_table(index="year", columns="state", values="value")

pre = [y for y in baseline_years() if y in wide.index]
post = [y for y in range(REPORTING_START, REPORTING_END + 1) if y in wide.index]
donors = [s for s in wide.columns if s != "WA"]
print(f"baseline period: {len(pre)} years, {pre[0]} to {pre[-1]}, excluding {TREATMENT_YEAR - 1}")
print(f"reporting period: {len(post)} years, {post[0]} to {post[-1]}")
print(f"untreated donor states available as placebos: {len(donors)}")

# %% [markdown]
# ## The first move: compare the periods
#
# Average consumption before, average consumption after, difference. It needs
# no model and no assumptions, which is exactly the problem: every trend,
# cycle and unrelated shock that falls between the two periods is charged to
# the intervention.

# %%
naive = prepost_difference(wide["WA"], pre, post)
print(f"apparent savings, pre versus post means: {naive:+.1f}%")

# %% [markdown]
# ## The second move: an Option C baseline
#
# The standard M&V approach. Fit a model to the baseline period, project it
# into the reporting period, and take the difference from actual consumption as
# avoided energy use. `mvbaseline.baselines.trend_baseline` does this with a
# linear time trend.
#
# A real Guideline 14 baseline would regress on weather and operating
# variables. Annual state industrial electricity has no monthly weather signal
# to regress on, and industrial load is far less weather sensitive than
# residential or commercial load in any case. Choosing a fuller predictor set
# is a decision that belongs with the estimator that uses it, in notebook `05`.
# What matters here is the shape of the method and the statistics used to
# accept it.

# %%
wa = trend_baseline(wide["WA"], pre, post)
print(f"avoided energy use:  {wa.avoided_percent:+.1f}%")
print(f"                     {wa.avoided_absolute:,.0f} billion Btu over {len(post)} years")
print(
    f"baseline CV(RMSE):   {wa.cv_rmse:.1f}%  (monthly guidance: under {CV_RMSE_GUIDANCE_MONTHLY:.0f}%)"
)
print(
    f"baseline NMBE:       {wa.nmbe:+.2f}%  (monthly guidance: within +/-{NMBE_GUIDANCE_MONTHLY:.0f}%)"
)
print(f"passes Guideline 14 monthly guidance: {wa.passes_monthly_guidance()}")

# %% [markdown]
# The baseline fits well by the standard an M&V reviewer would apply. Guideline
# 14's monthly guidance asks for CV(RMSE) under 15% and NMBE within plus or
# minus 5%, and this clears both comfortably.
#
# Two cautions before that reassures anyone. NMBE is zero by construction for
# an ordinary least squares fit with an intercept, so it validates nothing
# in sample. And Guideline 14 does not state thresholds for annual data;
# the monthly bar is quoted because it is the one people recognise, and annual
# models clear it easily because there is far less within-year variation left
# to explain.

# %%
fig, ax = plt.subplots(figsize=(9.5, 4.8))
ax.plot(wide.index, wide["WA"], color=PALETTE["treated"], lw=2, label="actual", zorder=3)
ax.plot(
    wa.projected.index,
    wa.projected,
    color=PALETTE["synthetic"],
    lw=2,
    ls="--",
    label="projected baseline (trend)",
    zorder=3,
)
fitted_pre = np.polyval(np.polyfit(pre, wide.loc[pre, "WA"], 1), pre)
ax.plot(pre, fitted_pre, color=PALETTE["synthetic"], lw=1.2, alpha=0.6, label="baseline fit")
ax.fill_between(wa.projected.index, wa.actual, wa.projected, color=PALETTE["synthetic"], alpha=0.18)
ax.axvline(TREATMENT_YEAR, color=PALETTE["reference_line"], lw=1, ls="--")
ax.set_xlim(1970, 2015)
ax.set_xlabel("year")
ax.set_ylabel(f"industrial electricity, billion Btu ({OUTCOME_MSN})")
ax.set_title(
    f"The Option C baseline reports {wa.avoided_percent:.0f}% avoided energy, "
    f"on a fit that passes Guideline 14",
    loc="left",
)
ax.legend(frameon=False, fontsize=9)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(PATHS.figures / "naive_option_c_baseline.png", dpi=200)
# fig

# %% [markdown]
# ## The test that breaks both methods
#
# There is no way to check either estimate against the truth for Washington,
# because the counterfactual is unobservable. That is the whole difficulty.
#
# But there are 39 states where the truth **is** known. None of them had a
# smelter curtailment, so for each one the correct answer is zero avoided
# energy. Running the identical procedure on every donor turns an unanswerable
# question into an answerable one: how much savings does this method report
# when there are none?

# %%
placebo = pd.DataFrame(
    [
        {
            "state": s,
            "prepost": prepost_difference(wide[s], pre, post),
            "option_c": (r := trend_baseline(wide[s], pre, post)).avoided_percent,
            "cv_rmse": r.cv_rmse,
            "passes_g14": r.passes_monthly_guidance(),
        }
        for s in donors
    ]
).set_index("state")

summary = (
    pd.DataFrame(
        {
            "pre versus post": placebo["prepost"].describe(percentiles=[0.1, 0.5, 0.9]),
            "Option C baseline": placebo["option_c"].describe(percentiles=[0.1, 0.5, 0.9]),
        }
    )
    .loc[["10%", "50%", "90%", "max"]]
    .round(1)
)
print("Apparent avoided energy use reported for states where the true effect is zero:\n")
summary

# %% [markdown]
# The median untreated state is credited with double-digit avoided energy use
# it never delivered. The cell below adds the part that should worry an M&V
# practitioner most.

# %%
print(
    f"donors reporting more than 20% avoided energy: {int((placebo['option_c'] > 20).sum())} of {len(placebo)}"
)
print(
    f"donors whose baseline passes Guideline 14:      {int(placebo['passes_g14'].sum())} of {len(placebo)}"
)
print(f"median CV(RMSE) across donor baselines:         {placebo['cv_rmse'].median():.1f}%")
print()
print(
    f"Washington's percentile among the placebos:     {(placebo['option_c'] < wa.avoided_percent).mean() * 100:.0f}th"
)

# %% [markdown]
# **This is the finding of the notebook.** Almost every donor baseline passes
# Guideline 14's fit criteria, and the same procedure still hands half of them
# a double-digit fictitious saving.
#
# The fit statistics are not broken and they are not being misapplied. They are
# answering a different question from the one being asked. **CV(RMSE) and NMBE
# measure how well the baseline model describes the baseline period. They say
# nothing about whether extrapolating it produces an unbiased counterfactual.**
# A model can track thirty years of history closely and still be the wrong
# shape for the thirty-first.
#
# Nor is this a precision problem that more data or an uncertainty band would
# fix. Guideline 14's fractional savings uncertainty quantifies variance around
# the projection. What the placebo distribution exposes is bias in its centre.
# A wider interval around a mis-centred estimate does not recover the truth,
# it just makes the wrongness less falsifiable.


# %% [markdown]
# ## The same test on the secondary outcome
#
# This repo carries both registered outcomes, industrial electricity (`ESICB`)
# and total industrial energy (`TEICB`), so that no finding rests on whichever
# series happens to show it best. The test above is a claim about the method,
# not about electricity, so it should hold on both. The cell runs the identical
# procedure on total industrial energy and sets the two side by side.

# %%
secondary = panel[panel["msn"] == SECONDARY_OUTCOME_MSN].pivot_table(
    index="year", columns="state", values="value"
)


def method_test(matrix):
    washington = trend_baseline(matrix["WA"], pre, post)
    fits = [trend_baseline(matrix[s], pre, post) for s in donors]
    donor_avoided = np.array([fit.avoided_percent for fit in fits])
    return {
        "Washington avoided %": washington.avoided_percent,
        "Washington CV(RMSE) %": washington.cv_rmse,
        "Washington passes Guideline 14": washington.passes_monthly_guidance(),
        "donors passing Guideline 14": sum(fit.passes_monthly_guidance() for fit in fits),
        "donor median avoided %": float(np.median(donor_avoided)),
        "donors above 20% avoided": int((donor_avoided > 20).sum()),
        "Washington's percentile among donors": (donor_avoided < washington.avoided_percent).mean()
        * 100,
    }


both_outcomes = pd.DataFrame(
    {OUTCOME_MSN: method_test(wide), SECONDARY_OUTCOME_MSN: method_test(secondary)}
)
both_outcomes

# %% [markdown]
# **The finding holds on total industrial energy, and it is weaker there.**
# Thirty-five of the 39 untreated states pass Guideline 14, one more than on
# electricity, and the same baseline still credits the median state with 8.0%
# avoided energy against 12.5% on electricity. Washington's own baseline passes
# too and reports 28.1%.
#
# The difference that matters is the last row. On electricity Washington sits
# above every placebo. On total industrial energy it sits at the 90th
# percentile: four states where nothing happened report more avoided energy
# than Washington does. The trend baseline cannot tell the treated state from
# the untreated ones on this series, which is a sharper version of the same
# warning, not a different one.
# %%
fig, ax = plt.subplots(figsize=(9.5, 4.6))
ax.hist(placebo["option_c"], bins=18, color=PALETTE["donor"], edgecolor="white", zorder=2)
ax.axvline(0, color=PALETTE["reference_line"], lw=1.2, zorder=3)
ax.text(0.6, ax.get_ylim()[1] * 0.94, "truth for every\ndonor state", fontsize=8.5, va="top")
ax.axvline(wa.avoided_percent, color=PALETTE["treated"], lw=2.2, zorder=4)
ax.text(
    wa.avoided_percent - 1.5,
    ax.get_ylim()[1] * 0.94,
    f"WA: {wa.avoided_percent:.0f}%",
    color=PALETTE["treated"],
    fontsize=9,
    ha="right",
    va="top",
)
ax.axvline(placebo["option_c"].median(), color=PALETTE["emphasis"], lw=1.6, ls="--", zorder=3)
ax.text(
    placebo["option_c"].median() + 1.2,
    ax.get_ylim()[1] * 0.62,
    f"median untreated\nstate: {placebo['option_c'].median():.0f}%",
    color=PALETTE["emphasis"],
    fontsize=8.5,
    va="top",
)
ax.set_xlabel("avoided energy use reported by the Option C baseline, percent")
ax.set_ylabel("number of states")
ax.set_title(
    "The same method credits untreated states with savings they never delivered",
    loc="left",
)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(PATHS.figures / "naive_placebo_distribution.png", dpi=200)
# fig

# %% [markdown]
# ## Why the baseline drifts high
#
# The mechanism is visible once the national series is on the page. US
# industrial electricity grew through most of the baseline period and then
# stopped, falling through the 2000s as manufacturing restructured and the 2001
# recession bit.
#
# A trend fitted to 1970 through 1999 keeps extrapolating the growth. The
# reporting period does not deliver it. The gap is booked as savings for
# whoever happens to be measured, which is why the placebo distribution sits
# well to the right of zero.

# %%
national = wide[donors].sum(axis=1)
national_baseline = trend_baseline(national, pre, post)

fig, ax = plt.subplots(figsize=(9.5, 4.4))
ax.plot(national.index, national / 1e6, color=PALETTE["neutral"], lw=2, label="actual, 39 donors")
ax.plot(
    national_baseline.projected.index,
    national_baseline.projected / 1e6,
    color=PALETTE["synthetic"],
    lw=2,
    ls="--",
    label="trend projected from 1970-1999",
)
ax.fill_between(
    national_baseline.projected.index,
    national_baseline.actual / 1e6,
    national_baseline.projected / 1e6,
    color=PALETTE["synthetic"],
    alpha=0.18,
)
ax.axvline(TREATMENT_YEAR, color=PALETTE["reference_line"], lw=1, ls="--")
ax.set_xlim(1970, 2015)
ax.set_xlabel("year")
ax.set_ylabel("industrial electricity, quadrillion Btu")
ax.set_title(
    f"Pooled across untreated states, the same baseline still finds "
    f"{national_baseline.avoided_percent:.0f}% of savings that no one delivered",
    loc="left",
    fontsize=10,
)
ax.legend(frameon=False, fontsize=9)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(PATHS.figures / "naive_national_drift.png", dpi=200)
# fig

# %% [markdown]
# ## Could a routine adjustment fix this?
#
# The obvious objection, and a good one. IPMVP's routine adjustments are not
# restricted to weather. They cover any independent variable expected to vary
# that can be measured and modelled, and the protocol names occupancy,
# operating hours and **production volume** explicitly. Regressing industrial
# energy on output is ordinary industrial M&V, and energy intensity
# normalisation is exactly that.
#
# So: add an activity variable to the baseline and the recession should net
# out. The panel carries commercial sector electricity for this test.
#
# Note carefully which variable is used and why. Adjusting for *industrial*
# output would be the intuitive move and is the wrong one, because the smelters
# closing **is** a reduction in industrial output. Adjusting for it would
# adjust away the intervention and return roughly zero savings by construction.
# In causal terms that is conditioning on a variable the treatment caused.
# Commercial load is used instead because the smelters do not drive it.

# %%
activity = panel[panel["msn"] == ACTIVITY_PROXY_MSN].pivot_table(
    index="year", columns="state", values="value"
)


def adjusted_baseline(state: str, use_trend: bool, use_activity: bool) -> tuple[float, float]:
    """Ordinary least squares baseline with the chosen regressors.

    Returns `(avoided percent, baseline CV(RMSE))`.
    """
    columns_pre = [np.ones(len(pre))]
    columns_post = [np.ones(len(post))]
    if use_trend:
        columns_pre.append(np.asarray(pre, float))
        columns_post.append(np.asarray(post, float))
    if use_activity:
        columns_pre.append(activity.loc[pre, state].to_numpy(float))
        columns_post.append(activity.loc[post, state].to_numpy(float))

    design_pre, design_post = np.column_stack(columns_pre), np.column_stack(columns_post)
    y_pre = wide.loc[pre, state].to_numpy(float)
    y_post = wide.loc[post, state].to_numpy(float)

    coefficients, *_ = np.linalg.lstsq(design_pre, y_pre, rcond=None)
    residuals = y_pre - design_pre @ coefficients
    cv_rmse = float(
        np.sqrt((residuals**2).sum() / (len(y_pre) - design_pre.shape[1])) / y_pre.mean() * 100
    )
    projected = design_post @ coefficients
    return float((projected - y_post).sum() / projected.sum() * 100), cv_rmse


specifications = {
    "trend only": (True, False),
    "activity only": (False, True),
    "trend + activity": (True, True),
}

comparison = pd.DataFrame(
    [
        {
            "baseline model": name,
            "WA avoided": adjusted_baseline("WA", *flags)[0],
            "WA CV(RMSE)": adjusted_baseline("WA", *flags)[1],
            "placebo median": np.median([adjusted_baseline(s, *flags)[0] for s in donors]),
            "placebo mean |error|": np.mean([abs(adjusted_baseline(s, *flags)[0]) for s in donors]),
            # Placebo test: Washington's rank among the 40 on avoided energy use,
            # and the share of units at least as extreme. A single-unit
            # baseline has no comparison path, so this is the test available.
            "WA rank of 40": 1
            + sum(
                adjusted_baseline(s, *flags)[0] > adjusted_baseline("WA", *flags)[0] for s in donors
            ),
        }
        for name, flags in specifications.items()
    ]
).set_index("baseline model")
comparison["p on avoided %"] = comparison["WA rank of 40"] / (len(donors) + 1)
comparison.round(3)

# %% [markdown]
# The adjustment barely moves anything. The placebo median falls from about
# 12.5% to about 11.7%, and the activity-only specification is worse on mean
# absolute error than the trend it replaced. Washington's own estimate shifts
# by a couple of points. Every specification ranks Washington first or second
# of 40 on avoided energy use, which says the curtailment was large, not that
# any of these baselines is unbiased.
#
# The reason is visible in one number.

# %%
wa_activity = activity["WA"]
print(
    f"WA commercial electricity, {TREATMENT_YEAR}: {(wa_activity[TREATMENT_YEAR] / wa_activity[TREATMENT_YEAR - 1] - 1) * 100:+.1f}%"
)
print(
    f"WA industrial electricity, {TREATMENT_YEAR}: {(wide.loc[TREATMENT_YEAR, 'WA'] / wide.loc[TREATMENT_YEAR - 1, 'WA'] - 1) * 100:+.1f}%"
)

# %% [markdown]
# The commercial sector barely registered 2001 while industry fell by almost
# half. A routine adjustment only helps if the adjustment variable actually
# tracks the confounder, and this one does not.
#
# A better proxy, real manufacturing output from the national accounts, would
# track it more closely and would then run straight into the structural problem
# above: the closer a variable gets to measuring industrial activity, the more
# of the treatment it absorbs. The usable version is output in sectors the
# intervention did not touch, which requires deciding which sectors those are,
# on a mechanism argument, before looking at the answer. That is the donor pool
# problem from notebook `01` wearing different clothes.
#
# Routine adjustment is not the tool for this job.

# %% [markdown]
# ## What IPMVP would actually do here
#
# A smelter permanently closing is not a routine variation at all. It is a
# change in a **static factor**, which IPMVP handles with a **non-routine
# adjustment**, and standard practice computes those by engineering calculation
# rather than by regression: capacity times specific energy consumption.
#
# That gives a *deemed* estimate to set against the *measured* ones this
# project will produce. It is the only number here that depends on no donor
# pool, no trend extrapolation and no assumption about what Washington would
# otherwise have done. `mvbaseline.engineering` carries the inventory, each
# capacity with its source, and reports a range rather than a point because
# every input is an assumption.

# %%
inventory = pd.DataFrame(
    [
        {"plant": s.name, "city": s.city, "capacity (tonnes)": round(s.capacity_tonnes)}
        for s in WASHINGTON_SMELTERS
    ]
).set_index("plant")
inventory

# %%
deemed = engineering_nra()
low_kwh, high_kwh = SPECIFIC_ENERGY_KWH_PER_TONNE
print(f"total capacity:        {deemed.capacity_tonnes:,.0f} tonnes per year")
print(f"specific energy range: {low_kwh:,.0f} to {high_kwh:,.0f} kWh per tonne")
print(
    f"deemed annual load:    {deemed.low_billion_btu:,.0f} to {deemed.high_billion_btu:,.0f} billion Btu"
)

# %% [markdown]
# Set that against the observed falls. Three comparisons, because which pair of
# years is chosen changes the answer materially and picking one quietly would
# be exactly the sort of move this project exists to avoid.

# %%
cross_check = []
for start, end in ((2000, 2001), (1999, 2001), (1999, 2002)):
    observed = float(wide.loc[start, "WA"] - wide.loc[end, "WA"])
    low, high = deemed.share_of(observed)
    cross_check.append(
        {
            "comparison": f"{start} to {end}",
            "observed fall (billion Btu)": round(observed),
            "explained by smelters, low": f"{low:.0f}%",
            "explained by smelters, high": f"{high:.0f}%",
        }
    )
pd.DataFrame(cross_check).set_index("comparison")

# %% [markdown]
# The engineering estimate accounts for essentially all of the single-year
# 2001 fall, and between roughly three fifths and three quarters of the
# peak-to-trough decline from 1999 to 2002.
#
# Both halves of that matter. The upper end of the first row exceeding 100%
# says the smelters cannot all have been running at nameplate through 2000,
# which is consistent with curtailment already being under way that year and
# with the 10% fall notebook `00` treats as anticipation. The third row says a
# meaningful share of the peak-to-trough decline was **not** smelters, which
# puts a ceiling on what any statistical estimate should be allowed to
# attribute to the intervention.
#
# That is a real constraint arriving from outside the statistical machinery,
# and it is available before any counterfactual is fitted. When notebooks `05`
# and `06` produce their estimates, this range is what they have to be
# reconciled against.

# %% [markdown]
# ## What survives
#
# Washington sits at the top of the placebo distribution, which is genuinely
# informative: whatever happened there was larger than anything that happened
# to an untreated state over the same decade. That is weak evidence of a real
# effect and it is worth having.
#
# What does not survive is the number. Subtracting the placebo median from
# Washington's estimate is the obvious repair and it is not good enough either,
# because the placebo spread is wide, the states are not exchangeable with
# Washington, and nothing in the procedure weights them by similarity.
#
# That last sentence is a specification for the next three notebooks. A
# comparison group, chosen on a defensible rule and weighted by similarity,
# with inference that uses the placebo distribution rather than ignoring it.

# %%
naive_estimates = pd.Series(
    {
        "pre versus post": naive,
        "Option C trend baseline": wa.avoided_percent,
        "Option C, less placebo median": wa.avoided_percent - placebo["option_c"].median(),
    },
    name="apparent avoided energy, percent",
).round(1)
naive_estimates.to_frame()

# %% [markdown]
# The headline numbers, written to `reports/results_naive_baselines.json` so the
# README and the published site read them rather than retyping them.

# %%
written = write_results(
    "naive_baselines",
    {
        "wa_trend_avoided_percent": wa.avoided_percent,
        "wa_trend_cv_rmse_percent": wa.cv_rmse,
        "donors_passing_g14": int(placebo["passes_g14"].sum()),
        "donors": len(placebo),
        "donor_median_avoided_percent": placebo["option_c"].median(),
        "secondary_donors_passing_g14": both_outcomes.loc[
            "donors passing Guideline 14", SECONDARY_OUTCOME_MSN
        ],
        "secondary_donor_median_avoided_percent": both_outcomes.loc[
            "donor median avoided %", SECONDARY_OUTCOME_MSN
        ],
    },
)
print(f"wrote {written.relative_to(PATHS.root).as_posix()}")

# %% [markdown]
# ---
# ## Closing
#
# **Finding:** Both single-unit methods report large avoided energy use for
# Washington, and the Option C baseline does so on a fit that passes ASHRAE
# Guideline 14's monthly guidance. Neither can be trusted, and the reason is
# demonstrable rather than theoretical: applied unchanged to 39 states where
# the true effect is zero, the same baseline reports a double-digit median
# saving and clears the same fit criteria for almost all of them. On total
# industrial energy the same holds with a smaller median, 8.0%, and Washington
# no longer stands above every untreated state.
#
# Guideline 14's statistics validate the baseline model's description of the
# baseline period. They are silent on whether projecting it forward yields an
# unbiased counterfactual, and here it does not, because the national trend
# broke at almost exactly the moment the study wants to measure.
#
# Adding a routine adjustment does not repair it. Commercial electricity moved
# 1.8% in 2001 against industry's 45%, so it carries almost none of the
# confounder, and the placebo median barely shifts. The variable that would
# track the confounder properly is industrial output, and adjusting for that
# would absorb the intervention itself. Routine adjustment is the wrong
# instrument for a change in a static factor.
#
# The right instrument, in IPMVP's own terms, is a non-routine adjustment
# computed from engineering. Washington's six smelters carried roughly 1.07
# million tonnes of capacity, implying 47,000 to 62,000 billion Btu a year.
# That accounts for essentially all of the single-year 2001 fall and between
# three fifths and three quarters of the 1999 to 2002 decline, which puts a
# ceiling on how much any statistical estimate should attribute to the
# intervention. It is the one number in this project that depends on no donor
# pool and no counterfactual.
#
# **Next:** `03_donor_pool` builds the comparison group that these methods
# lack, and confronts the problem that the states most similar to Washington
# were hit by the same shock.
