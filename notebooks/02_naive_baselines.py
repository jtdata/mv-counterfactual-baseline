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
# ASHRAE Guideline 14 fit statistics that fail to catch either of them, and the
# placebo distribution that shows why. Charts in `reports/figures/`.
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
    OUTCOME_MSN,
    PATHS,
    REPORTING_END,
    REPORTING_START,
    TREATMENT_YEAR,
)
from mvbaseline.panel import baseline_years
from mvbaseline.plotting import PALETTE, set_style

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
print("Apparent savings reported for states where the true effect is zero:\n")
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
# Guideline 14's fit criteria, and the same procedure still hands most of them
# a large fictitious saving.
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
# ---
# ## Closing
#
# **Finding:** Both single-unit methods report large avoided energy use for
# Washington, and the Option C baseline does so on a fit that passes ASHRAE
# Guideline 14's monthly guidance. Neither can be trusted, and the reason is
# demonstrable rather than theoretical: applied unchanged to 39 states where
# the true effect is zero, the same baseline reports a double-digit median
# saving and clears the same fit criteria for almost all of them.
#
# Guideline 14's statistics validate the baseline model's description of the
# baseline period. They are silent on whether projecting it forward yields an
# unbiased counterfactual, and here it does not, because the national trend
# broke at almost exactly the moment the study wants to measure.
#
# The three naive numbers in the table above span a wide range, and there is
# nothing internal to the method that says which is closest to the truth.
#
# **Next:** `03_donor_pool` builds the comparison group that these methods
# lack, and confronts the problem that the states most similar to Washington
# were hit by the same shock.
