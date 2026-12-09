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
# # 05 Synthetic control, with the inference
#
# **Question this notebook answers:** what is the effect, and how confident can
# anyone be in it?
#
# **Consumes:** `data/processed/panel.parquet` and the raw SEDS extract, for
# the predictor set registered in ADR-0005.
#
# **Produces:** the elaborated specification and the specification test it
# fails, placebo inference in space with the permutation p-value, the placebo
# in time that establishes a noise floor, and a reported result that does not
# reach conventional significance on the pre-registered test statistic. Charts
# in `reports/figures/`.
#
# **Runtime:** Under a minute, despite running the nested predictor
# optimisation at several search budgets.
#
# ---
#
# This notebook owes the previous three two things.
#
# Notebook `03` fitted the synthetic control on the outcome path alone and
# found the donor weights barely identified: 39 donors against 30 baseline
# years, and removing one donor moved the headline 8.5 points while costing 2%
# of baseline fit. The stated remedy was to add predictors, so that more
# matching targets leave fewer donor combinations satisfying them all. That is
# ADR-0005 and it is tried here.
#
# Notebook `04` produced a number and no inference at all, because with one
# treated unit there is nothing to compute a standard error from. This notebook
# supplies the inference the repo's own rules demand before any estimate ships.
#
# Both attempts return uncomfortable answers, and both are reported as they
# came out.

# %%
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from mvbaseline.config import (
    ANTICIPATION_YEARS,
    BASELINE_START,
    OUTCOME_MSN,
    PATHS,
    REPORTING_END,
    REPORTING_START,
    SECONDARY_OUTCOME_MSN,
    TREATMENT_YEAR,
)
from mvbaseline.engineering import engineering_nra
from mvbaseline.inference import (
    CREDIBILITY_MULTIPLES,
    backdate,
    filter_on_pre_fit,
    permutation_p_value,
    placebo_in_space,
    scaled_gap_distribution,
)
from mvbaseline.panel import baseline_years
from mvbaseline.plotting import PALETTE, set_style
from mvbaseline.predictors import build_predictors, standardise
from mvbaseline.results import write_results
from mvbaseline.seds import load_seds
from mvbaseline.synth import _weights_from_v, fit_synthetic_control, fit_with_predictors

PATHS.ensure()
set_style()

#: Declared here rather than chosen after seeing the answers. The sensitivity
#: of the fit to this number is itself reported below.
SEARCH_RESTARTS = 30
SEARCH_SEED = 0

panel = pd.read_parquet(PATHS.processed / "panel.parquet")
wide = panel[panel["msn"] == OUTCOME_MSN].pivot_table(index="year", columns="state", values="value")
pre = [y for y in baseline_years() if y in wide.index]
post = [y for y in range(REPORTING_START, REPORTING_END + 1) if y in wide.index]
donors = [s for s in wide.columns if s != "WA"]

seds = load_seds()
predictors = standardise(build_predictors(seds, ["WA", *donors], pre))

print(f"baseline {pre[0]} to {pre[-1]}, reporting {post[0]} to {post[-1]}")
print(f"donors {len(donors)}, predictors {len(predictors)}")
print(list(predictors.index))

# %% [markdown]
# ## The elaborated specification
#
# Notebook `03` used one matching target, the pre-treatment outcome path, with
# every year weighted equally. In the notation of Abadie, Diamond and
# Hainmueller that makes the predictor weight matrix `V` the identity.
#
# The full method matches on a predictor vector instead and estimates `V` as
# well. The nesting is worth stating because it is the part people skip:
#
# * **Inner problem.** Given `V`, choose donor weights `W` on the simplex to
#   minimise the `V`-weighted distance between Washington's predictors and the
#   donor combination's.
# * **Outer problem.** Choose `V` to minimise the resulting error on the
#   *pre-treatment outcome path*.
#
# So `V` is not chosen to balance the predictors. It is chosen so that the
# predictors it emphasises yield a counterfactual that tracks the outcome. A
# well-measured predictor can end up with zero weight simply because matching
# on it does not help reproduce the baseline.
#
# The predictor set is ADR-0005: three baseline sub-period means of the
# outcome, plus seven structural characteristics built from the same SEDS
# extract. Real state GDP is excluded because SEDS carries it only from 1997,
# which is two years of a thirty-year baseline.

# %%
outcome_only = fit_synthetic_control(wide, "WA", donors, pre, post)
elaborated = fit_with_predictors(
    wide, predictors, "WA", donors, pre, post, restarts=SEARCH_RESTARTS, seed=SEARCH_SEED
)

comparison = pd.DataFrame(
    {
        "pre-RMSPE": [outcome_only.pre_rmspe, elaborated.pre_rmspe],
        "pre-RMSPE, % of level": [
            outcome_only.pre_rmspe / wide.loc[pre, "WA"].mean() * 100,
            elaborated.pre_rmspe / wide.loc[pre, "WA"].mean() * 100,
        ],
        "RMSPE ratio": [outcome_only.rmspe_ratio, elaborated.rmspe_ratio],
        "avoided %": [outcome_only.avoided_percent, elaborated.avoided_percent],
        "donors used": [(outcome_only.weights > 0).sum(), (elaborated.weights > 0).sum()],
    },
    index=["outcome path only (notebook 03)", "predictors with fitted V (ADR-0005)"],
).round(2)
print(
    f"outer evaluations: {elaborated.outer_evaluations:,} across {elaborated.restarts_used} starts"
)
comparison

# %% [markdown]
# **The elaborated specification fits the baseline worse.** That is the first
# thing to notice and it is not a rounding difference: the pre-treatment error
# rises from 6.9% of Washington's level to about 8%.
#
# The reason is structural rather than a bug. Matching on the outcome path
# gives the optimiser thirty targets, one per baseline year. Matching on
# predictors gives it ten summary numbers. Summarising throws information away,
# and the inner problem then minimises predictor distance rather than outcome
# distance. The outer loop can only choose among the donor combinations the
# predictor route can reach.

# %%
pd.concat(
    [
        elaborated.predictor_weights.rename("V"),
        elaborated.predictor_balance[["treated", "synthetic", "gap"]],
    ],
    axis=1,
).round(3)

# %% [markdown]
# **`V` collapses onto a single predictor.** All the weight goes to the
# industrial share of total energy, and none to anything else. Not a little to
# the others: zero, to three decimal places.
#
# The `gap` column then needs reading carefully, because it looks better than
# it is. Six of the ten predictors are matched almost exactly, and only one of
# those six was paid for. The selected predictor is matched by construction,
# since the inner problem minimises its distance. The three outcome lags are
# matched because they *are* the outcome: they are baseline sub-period means of
# the series the outer objective is fitting, so any donor combination the outer
# loop likes reproduces them automatically. The gas and petroleum shares carry
# no weight and are matched anyway, because the donor mix that fits the outcome
# happens to share Washington's split on those two fuels. None of the six is
# evidence the predictor set did anything.
#
# The predictors carrying genuinely independent information are the ones left
# unmatched, and the gaps are large in standardised units:
#
# | Predictor | Gap, standard deviations |
# |---|---|
# | Electric share of industrial energy | 2.08 |
# | Population | 1.21 |
# | Coal share of industrial energy | 0.95 |
# | Commercial electricity | 0.73 |
#
# Washington's electro-intensity, the characteristic that made it exposed in
# the first place, is two standard deviations away from its counterfactual's.
# The synthetic control reproduces Washington's electricity history while
# resembling almost nothing about how Washington's industry is put together.
#
# This is the outer objective doing what it was told. `V` was asked to minimise
# outcome error, not to balance predictors, so predictors that do not help
# reproduce the baseline were discarded. A reader shown a balance table with
# `V` beside it might take the zeros as evidence those characteristics do not
# matter. They are evidence of what the objective rewarded.

# %%
elaborated.weights[elaborated.weights > 0].to_frame().round(3)

# %% [markdown]
# The donor list is the second warning. **Maine carries the largest weight at
# 28%**, ahead of New York and North Carolina, with South Carolina also
# admitted. Whatever Maine shares with Washington, it is not an industrial base
# built on cheap hydroelectric power and primary aluminium smelting. Compare
# notebook `03`'s outcome-path weights, which fell on Pennsylvania, Maryland,
# Minnesota, New York, Texas and Ohio: large industrial states, plausible on
# their face even where notebook `03` showed the weights were fragile.
#
# Notebook `03` warned that with more donors than baseline years many donor
# combinations fit about equally well. Compressing thirty matching targets into
# ten, then letting the optimiser spend all of `V` on one of them, makes that
# worse rather than better.

# %% [markdown]
# ### Is `V` identified at all?
#
# The honest check is to ask whether the fitted `V` is a point the data chose,
# or one point in a set the data cannot distinguish between.

# %%
donor_predictors = predictors.loc[:, donors].to_numpy(float)
treated_predictors = predictors.loc[:, "WA"].to_numpy(float)
y_pre = wide.loc[pre, "WA"].to_numpy(float)
x_pre = wide.loc[pre, donors].to_numpy(float)


def pre_rmspe_at(v: np.ndarray) -> float:
    """Baseline error when the predictor weights are `v`."""
    weights = _weights_from_v(
        np.clip(np.asarray(v, dtype=float), 1e-12, None), donor_predictors, treated_predictors
    )
    return float(np.sqrt(((y_pre - x_pre @ weights) ** 2).mean()))


single = {}
for position, name in enumerate(predictors.index):
    isolated = np.zeros(len(predictors))
    isolated[position] = 1.0
    single[name] = pre_rmspe_at(isolated)

uniform = pre_rmspe_at(np.full(len(predictors), 1 / len(predictors)))
pd.Series(
    {
        "all weight on one predictor, best": min(single.values()),
        "all weight on one predictor, worst": max(single.values()),
        "uniform V": uniform,
        "optimised V": elaborated.pre_rmspe,
        "outcome path, no predictors at all": outcome_only.pre_rmspe,
    },
    name="pre-treatment RMSPE, billion Btu",
).round(0).to_frame()

# %% [markdown]
# Optimising `V` genuinely helps against a uniform `V`, so the outer loop is
# doing something. It never gets near the specification that uses no predictors
# at all.
#
# The stronger test is whether the search converges. It is a derivative-free
# search over a non-convex surface, so the answer depends on how many starting
# points it is given, and that dependence is measurable.

# %%
budgets = []
for restarts in (4, 12, SEARCH_RESTARTS):
    for seed in (0, 1):
        trial = fit_with_predictors(
            wide, predictors, "WA", donors, pre, post, restarts=restarts, seed=seed
        )
        budgets.append(
            {
                "restarts": restarts,
                "seed": seed,
                "pre-RMSPE": trial.pre_rmspe,
                "avoided %": trial.avoided_percent,
                "top predictor": trial.predictor_weights.idxmax(),
                "donors used": int((trial.weights > 0).sum()),
            }
        )
budget_table = pd.DataFrame(budgets).round(1)
budget_table

# %% [markdown]
# **The estimate moves with the search budget, not with the data.** Avoided
# energy use ranges from 35.7% to 45.5% across these six runs, a spread of
# nearly ten points. The baseline fit improves monotonically as starting points
# are added, from about 11,400 to about 8,900, so the outer search has not
# converged even at thirty restarts.
#
# Worst of all, **the `top predictor` column changes outright.** At four
# restarts `V` selects the 1970s outcome mean, at twelve the 1980s outcome
# mean, at thirty the industrial share of total energy. The quantity the method
# advertises as estimated, how much each predictor matters, is here a function
# of how long the optimiser was allowed to run.
#
# That is disqualifying for a headline number. A result depending on how many
# times a search was restarted is a property of the search.
#
# The one consolation is the direction. At the largest budget the two seeds
# land 1.0 and 2.6 points from the outcome-path answer, having differed from
# each other by 8.3 points at an intermediate budget. Where the search does best it comes closest
# to the simpler specification, which is weak evidence that 38% is not an
# artefact of the notebook `03` simplification.

# %%
fig, (ax_fit, ax_estimate) = plt.subplots(
    1, 2, figsize=(10, 4.2), constrained_layout=True, sharex=True
)

for seed, marker in ((0, "o"), (1, "s")):
    subset = budget_table[budget_table["seed"] == seed]
    ax_fit.plot(
        subset["restarts"],
        subset["pre-RMSPE"],
        marker=marker,
        color=PALETTE["emphasis"],
        lw=1.6,
        label=f"seed {seed}",
    )
    ax_estimate.plot(
        subset["restarts"],
        subset["avoided %"],
        marker=marker,
        color=PALETTE["emphasis"],
        lw=1.6,
        label=f"seed {seed}",
    )

ax_fit.axhline(
    outcome_only.pre_rmspe,
    color=PALETTE["synthetic"],
    lw=1.8,
    ls="--",
    label="outcome-path specification",
)
ax_fit.set_ylabel("pre-treatment RMSPE\n(billion Btu)")
ax_fit.set_xlabel("optimiser restarts")
ax_fit.set_title("The elaboration never catches the simpler fit")
ax_fit.legend(fontsize=9)

ax_estimate.axhline(
    outcome_only.avoided_percent,
    color=PALETTE["synthetic"],
    lw=1.8,
    ls="--",
    label="outcome-path specification",
)
ax_estimate.set_ylabel("avoided energy use (%)")
ax_estimate.set_xlabel("optimiser restarts")
ax_estimate.set_title("And its answer depends on the search budget")
ax_estimate.legend(fontsize=9)

fig.savefig(PATHS.figures / "synth_specification_test.png", dpi=200)
plt.show()

# %% [markdown]
# ### The specification test, decided
#
# ADR-0005 proposed the elaborated specification. On the evidence above it is
# rejected and the notebook `03` specification stands as the headline:
#
# | Check | Outcome path | Predictors with fitted V |
# |---|---|---|
# | Baseline fit | 6.9% of level | 8.0%, never better at any budget |
# | Stability | deterministic | 35.7% to 45.5% across search budgets |
# | Predictor balance | not applicable | `V` on one predictor, four others off by 0.7 to 2.1 SD |
# | Which predictor `V` picks | not applicable | changes with the search budget |
# | Donor plausibility | large industrial states | Maine the largest donor at 28% |
#
# This is what a pre-registered specification test looks like when the
# elaboration loses. ADR-0005 is not deleted and the predictor set is not
# quietly tuned until it wins. It is recorded, tried, and reported as
# unsuccessful, and the inference below runs on the registered specification.

# %% [markdown]
# ## Placebo in space
#
# With one treated unit there is no standard error worth printing. A standard
# error describes sampling variability across many units; there is one treated
# unit and it was not sampled.
#
# The permutation alternative is to apply the identical procedure to every
# donor in turn, pretending each was treated in 2001, and ask where Washington
# falls in the resulting distribution. Washington is excluded from every
# placebo's donor pool, because letting a genuinely treated state help build an
# untreated state's counterfactual would inflate that placebo's gap and make
# the real effect look less exceptional than it is.

# %%
placebos = placebo_in_space(wide, "WA", donors, pre, post)
baseline_levels = wide.loc[pre].mean()
placebos["pre_rmspe_pct"] = placebos["pre_rmspe"] / baseline_levels[placebos.index] * 100
print(f"units fitted: {len(placebos)}")
placebos.sort_values("rmspe_ratio", ascending=False).head(12).round(2)

# %%
scaled_gaps = scaled_gap_distribution(wide, "WA", donors, pre, post)

# Two placebo states swing by more than 100% of their own baseline level,
# which on an unclipped axis compresses everything else into a band and hides
# the comparison the chart exists to make. The frame is clipped and the count
# of states leaving it is stated, rather than dropping them silently.
FRAME = 110.0
outside = [unit for unit in scaled_gaps.columns if scaled_gaps[unit].abs().max() > FRAME]

fig, ax = plt.subplots(figsize=(9.5, 5.2), constrained_layout=True)
for unit in scaled_gaps.columns:
    if unit == "WA":
        continue
    ax.plot(scaled_gaps.index, scaled_gaps[unit], color=PALETTE["donor"], lw=0.9, alpha=0.7)
ax.plot(scaled_gaps.index, scaled_gaps["WA"], color=PALETTE["treated"], lw=2.4, label="Washington")
ax.set_ylim(-FRAME, FRAME)
ax.axhline(0, color=PALETTE["reference_line"], lw=1)
ax.axvline(TREATMENT_YEAR, color=PALETTE["reference_line"], lw=1, ls=":")
ax.axvspan(
    ANTICIPATION_YEARS[0] - 0.5,
    ANTICIPATION_YEARS[0] + 0.5,
    color=PALETTE["emphasis"],
    alpha=0.15,
)
ax.plot([], [], color=PALETTE["donor"], lw=0.9, label="39 placebo states")
ax.set_xlabel("year")
ax.set_ylabel("gap to own synthetic control,\n% of baseline level")
ax.set_title("Washington leaves the placebo crowd, and several placebos leave it too")
ax.annotate(
    f"{len(outside)} placebo states leave this frame entirely: {', '.join(outside)}",
    xy=(pre[0] + 1, -FRAME + 8),
    fontsize=8.5,
    color=PALETTE["neutral"],
)
ax.legend(loc="lower right", fontsize=9)
ax.set_xlim(pre[0], post[-1])
fig.savefig(PATHS.figures / "synth_placebo_gaps.png", dpi=200)
plt.show()

# %% [markdown]
# Washington's path is among the deepest in the reporting period, which is the
# picture this method is usually shown with and the reason it persuades. It is
# also visibly not alone: several placebo states swing a long way in both
# directions, and the crowd is wide before 2001 as well as after. Two states
# leave the frame entirely, which is the visual signature of the badly fitted
# placebos that the next section shows the credibility filter failing to
# remove.
#
# The eye is not a test, and here it is a generous one. The test is the rank.

# %% [markdown]
# ### The pre-registered statistic
#
# This repo's `CLAUDE.md` nominates the RMSPE ratio, post-period error over
# pre-period error, which is Abadie's test statistic. It is registered, so it
# is the result, whatever it says.

# %%
registered = permutation_p_value(placebos, "rmspe_ratio")
pd.Series(
    {
        "Washington's RMSPE ratio": registered.statistic,
        "rank among 40 units": registered.rank,
        "p-value": registered.p_value,
        "smallest p attainable with 39 donors": registered.smallest_attainable,
    },
    name="registered test",
).round(3).to_frame()

# %% [markdown]
# **Washington ranks eleventh of forty and the p-value is 0.275. The
# pre-registered test does not reject the null of no effect.**
#
# That is the result. Before anything else is said about it, it is worth
# working out exactly why a state whose industrial electricity fell 45% in one
# year, more than in any other year of its own sixty-year record, does not clear a
# permutation test. There are two reasons and both are diagnosable.

# %%
above = placebos[placebos["rmspe_ratio"] > registered.statistic]
pd.Series(
    {
        "units with a larger RMSPE ratio than WA": len(above),
        "of those, units whose consumption ROSE against their control": int(
            (above["avoided_percent"] < 0).sum()
        ),
        "their median avoided %": above["avoided_percent"].median(),
        "their median pre-fit, % of own level": above["pre_rmspe_pct"].median(),
        "Washington's avoided %": placebos.loc["WA", "avoided_percent"],
        "Washington's pre-fit, % of own level": placebos.loc["WA", "pre_rmspe_pct"],
        "Washington's rank on baseline fit (1 = best)": int(
            (placebos["pre_rmspe_pct"] < placebos.loc["WA", "pre_rmspe_pct"]).sum() + 1
        ),
    },
    name="why the ratio does not reject",
).round(2).to_frame()

# %% [markdown]
# **Reason one: the ratio is two-sided and the question is not.** The RMSPE
# ratio measures how far the reporting period departs from the baseline fit,
# in either direction. More than half the units ranked above Washington
# consumed *more* than their synthetic control, not less. Massachusetts has the
# largest ratio in the panel, 23.2, on an avoided energy use of **minus 25%**:
# its industrial electricity rose sharply against its counterfactual. As a
# measure of "something happened here" that is fine. As a comparison for a
# study asking whether consumption fell, it puts Washington in a queue behind
# states that moved the other way.
#
# **Reason two: Washington's own baseline fit is mediocre, and the ratio
# divides by it.** At 6.9% of its own level, Washington's pre-treatment error
# ranks 26th of 40. The states above it on the ratio fit their baselines about
# three times more tightly, so a moderate post-period wobble produces a large
# ratio. Washington is penalised in the denominator for being a state the
# method finds hard to track, which notebook `03` had already established.

# %% [markdown]
# ### The credibility filter, which does not help here
#
# Abadie's applications discard placebos that never fitted their own baseline,
# keeping units whose pre-treatment error is within some multiple of the
# treated unit's. The multiple is arbitrary, so the whole ladder is reported
# rather than one rung.

# %%
ladder = []
for multiple in CREDIBILITY_MULTIPLES:
    kept = filter_on_pre_fit(placebos, multiple)
    result = permutation_p_value(kept, "rmspe_ratio")
    ladder.append(
        {
            "pre-fit multiple": multiple,
            "units kept": result.n_units,
            "WA rank": result.rank,
            "p-value": result.p_value,
        }
    )
pd.DataFrame(ladder).set_index("pre-fit multiple").round(3)

# %% [markdown]
# The filter has almost no bite, and the reason is the same as reason two. It
# keeps units fitting within a multiple of *Washington's* error, and
# Washington's error is large, so even the tightest rung on the ladder drops
# barely any states and the rank does not move.
#
# The filter is built for the usual case, where the treated unit fits its
# baseline tightly and the badly fitted placebos are the noise to be removed.
# Here the treated unit is one of the badly fitted units.

# %% [markdown]
# ### The other statistics, reported and not chosen
#
# Four defensible test statistics can be computed from the same placebo
# distribution. Only the first was registered. The rest appear here as
# diagnosis, and it would be straightforwardly dishonest to promote one of them
# to the headline now that the registered one has been seen.

# %%
placebos["signed_ratio"] = np.where(
    placebos["avoided_percent"] > 0, placebos["rmspe_ratio"], -placebos["rmspe_ratio"]
)
placebos["fit_adjusted_effect"] = placebos["avoided_percent"] / placebos["pre_rmspe_pct"]

statistics = {
    "RMSPE ratio (registered)": "rmspe_ratio",
    "RMSPE ratio, signed one-sided": "signed_ratio",
    "avoided energy use, %": "avoided_percent",
    "avoided % divided by baseline-fit %": "fit_adjusted_effect",
}
rows = []
for label, column in statistics.items():
    result = permutation_p_value(placebos, column)
    rows.append(
        {
            "statistic": label,
            "one-sided": column != "rmspe_ratio",
            "WA value": result.statistic,
            "rank": result.rank,
            "p-value": result.p_value,
        }
    )
statistic_table = pd.DataFrame(rows).set_index("statistic").round(3)
statistic_table

# %%
fig, ax = plt.subplots(figsize=(9.5, 4.6), constrained_layout=True)

rose = placebos.drop("WA")["avoided_percent"] < 0
ax.scatter(
    placebos.drop("WA").loc[~rose, "rmspe_ratio"],
    placebos.drop("WA").loc[~rose, "avoided_percent"],
    s=48,
    color=PALETTE["donor"],
    label="placebo, consumption fell",
)
ax.scatter(
    placebos.drop("WA").loc[rose, "rmspe_ratio"],
    placebos.drop("WA").loc[rose, "avoided_percent"],
    s=48,
    facecolors="none",
    edgecolors=PALETTE["neutral"],
    label="placebo, consumption rose",
)
ax.scatter(
    [placebos.loc["WA", "rmspe_ratio"]],
    [placebos.loc["WA", "avoided_percent"]],
    s=160,
    color=PALETTE["treated"],
    zorder=3,
    label="Washington",
)
ax.axvline(placebos.loc["WA", "rmspe_ratio"], color=PALETTE["treated"], lw=1, ls=":")
ax.axhline(0, color=PALETTE["reference_line"], lw=1)
ax.annotate(
    f"{len(above)} units sit to the right of Washington\n"
    f"{int((above['avoided_percent'] < 0).sum())} of them because consumption ROSE",
    xy=(placebos.loc["WA", "rmspe_ratio"], -45),
    xytext=(8, 0),
    textcoords="offset points",
    fontsize=9,
    color=PALETTE["neutral"],
)
ax.set_xlabel("RMSPE ratio, the registered test statistic")
ax.set_ylabel("avoided energy use (%)")
ax.set_title("The registered statistic ranks Washington behind states that moved the other way")
ax.legend(loc="upper right", fontsize=9)
fig.savefig(PATHS.figures / "synth_test_statistic.png", dpi=200)
plt.show()

# %% [markdown]
# The p-value spans 0.025 to 0.275 across four statistics that a competent
# analyst could defend, and the registered one is the least favourable. On
# avoided energy use itself Washington is first of forty, which is the smallest
# p-value 39 donors can produce.
#
# The lesson is not that the registered statistic was a poor choice, though it
# was. It is that **the pre-registration was incomplete.** ADR-0002, 0003 and
# 0004 fixed the treatment year, the donor pool and the outcome, and everyone
# involved believed the design was locked. The test statistic was left to a
# sentence in `CLAUDE.md`, and it turns out to move the p-value by an order of
# magnitude. A researcher degree of freedom that nobody thought to register is
# still a researcher degree of freedom.

# %% [markdown]
# ## Placebo in time
#
# Placebo in space asks whether other units show the same thing. Placebo in
# time asks a different question: does the method invent effects in periods
# where nothing happened?
#
# The estimator is refitted with the intervention moved back into the baseline.
# The fake reporting period is cut off before 2000, so no genuinely treated or
# anticipating year can enter. Whatever gap comes back is manufactured, and it
# sets a floor below which an estimate means nothing.

# %%
backdated = []
for fake_year in (1985, 1988, 1991, 1994):
    fitted = backdate(
        wide,
        "WA",
        donors,
        fake_year,
        real_baseline_start=BASELINE_START,
        real_treatment_year=TREATMENT_YEAR,
        anticipation_years=ANTICIPATION_YEARS,
        reporting_length=len(post),
    )
    backdated.append(
        {
            "pretend treatment year": fake_year,
            "baseline years": len(fitted.pre_years),
            "reporting window": f"{min(fitted.post_years)}-{max(fitted.post_years)}",
            "pre-RMSPE": fitted.pre_rmspe,
            "avoided %": fitted.avoided_percent,
        }
    )
backdate_table = pd.DataFrame(backdated).set_index("pretend treatment year").round(1)
backdate_table

# %%
fig, ax = plt.subplots(figsize=(9, 4.2), constrained_layout=True)

positions = np.arange(len(backdate_table) + 1)
values = [*backdate_table["avoided %"], outcome_only.avoided_percent]
labels = [*(str(year) for year in backdate_table.index), f"{TREATMENT_YEAR}\n(real)"]
colours = [*[PALETTE["donor"]] * len(backdate_table), PALETTE["treated"]]
ax.bar(positions, values, color=colours, width=0.62)
floor = backdate_table["avoided %"].abs().max()
ax.axhspan(-floor, floor, color=PALETTE["neutral"], alpha=0.15)
ax.annotate(
    f"noise floor from backdating: plus or minus {floor:.0f}%",
    xy=(0, floor),
    xytext=(0, 6),
    textcoords="offset points",
    fontsize=9,
    color=PALETTE["neutral"],
)
ax.axhline(0, color=PALETTE["reference_line"], lw=1)
ax.set_xticks(positions)
ax.set_xticklabels(labels)
ax.set_xlabel("year the intervention is pretended to occur")
ax.set_ylabel("avoided energy use (%)")
ax.set_title("Backdating manufactures effects of up to 13%, so 38% is signal above noise")
fig.savefig(PATHS.figures / "synth_backdating.png", dpi=200)
plt.show()

# %% [markdown]
# Moving the intervention into the baseline produces apparent effects ranging
# from about minus 7% to plus 13%, in windows where nothing happened. The
# method does not return zero on null data, which is exactly what notebook
# `02` found when its trend baseline credited 39 untreated states with a
# double-digit median of apparent avoided energy use.
#
# This is more useful than it is discouraging. It establishes a scale. An
# estimate of 13% from this design would be indistinguishable from the noise it
# produces on quiet periods. The real estimate is about three times that, which
# is the clearest positive evidence in this notebook.
#
# It also puts the secondary outcome in perspective. Notebook `04` produced a
# drift-adjusted total-energy estimate of 18.9%, which sits uncomfortably close
# to this floor.

# %% [markdown]
# ## Leave-one-out and the second outcome
#
# Notebook `03` established that dropping a single donor moves the headline by
# up to 8.5 points while costing 2% of baseline fit. That result is on the
# specification retained here, so it stands unchanged and is not recomputed.
# What is worth adding is the same inference on the secondary outcome.

# %%
outcomes = []
for msn in (OUTCOME_MSN, SECONDARY_OUTCOME_MSN):
    matrix = panel[panel["msn"] == msn].pivot_table(index="year", columns="state", values="value")
    fitted = fit_synthetic_control(matrix, "WA", donors, pre, post)
    unit_placebos = placebo_in_space(matrix, "WA", donors, pre, post)
    ratio_test = permutation_p_value(unit_placebos, "rmspe_ratio")
    effect_test = permutation_p_value(unit_placebos, "avoided_percent")
    outcomes.append(
        {
            "outcome": msn,
            "avoided %": fitted.avoided_percent,
            "annual gap, billion Btu": -fitted.att,
            "RMSPE ratio": fitted.rmspe_ratio,
            "registered p (ratio)": ratio_test.p_value,
            "rank (ratio)": ratio_test.rank,
            "p on avoided %": effect_test.p_value,
            "rank (avoided %)": effect_test.rank,
        }
    )
pd.DataFrame(outcomes).set_index("outcome").round(3)

# %% [markdown]
# The secondary outcome is weaker on every measure, as it has been throughout.
# Total industrial energy dilutes an electricity shock with natural gas and
# petroleum, so both the effect and its rank fall. Neither outcome rejects
# under the registered statistic.

# %% [markdown]
# ## The one piece of evidence that needs no counterfactual

# %%
deemed = engineering_nra()
implied = -outcome_only.att
pd.Series(
    {
        "engineering NRA, low (billion Btu/yr)": deemed.low_billion_btu,
        "engineering NRA, high (billion Btu/yr)": deemed.high_billion_btu,
        "synthetic control annual gap (billion Btu/yr)": implied,
        "gap as % of deemed, high end": implied / deemed.low_billion_btu * 100,
        "gap as % of deemed, low end": implied / deemed.high_billion_btu * 100,
        "backdating noise floor, % of the estimate": floor / outcome_only.avoided_percent * 100,
    },
    name="external check",
).round(1).to_frame()

# %% [markdown]
# The bottom-up engineering estimate from notebook `02` depends on no donor
# pool, no counterfactual, no test statistic and no optimiser. Washington's six
# smelters carried about 1.07 million tonnes of capacity, implying 47,000 to
# 62,000 billion Btu a year at published specific energy consumption. The
# synthetic control's annual gap accounts for 71% to 93% of that.
#
# Two independent calculations agreeing to within 30% is not proof, and it is
# the strongest evidence here. It is worth noticing that the firmest number in
# a project about counterfactual estimation came from a capacity list and a
# textbook conversion factor.

# %% [markdown]
# The headline numbers, written to `reports/results_synthetic_control.json` so
# the README and the published site read them rather than retyping them.

# %%
written = write_results(
    "synthetic_control",
    {
        "avoided_percent": outcomes[0]["avoided %"],
        "annual_gap_billion_btu": outcomes[0]["annual gap, billion Btu"],
        "registered_rank": registered.rank,
        "registered_units": registered.n_units,
        "registered_p": registered.p_value,
        "p_floor": registered.smallest_attainable,
        "avoided_rank": int(outcomes[0]["rank (avoided %)"]),
        "backdating_max_percent": floor,
        "deemed_low_billion_btu": deemed.low_billion_btu,
        "deemed_high_billion_btu": deemed.high_billion_btu,
        "gap_share_of_deemed_low_percent": implied / deemed.high_billion_btu * 100,
        "gap_share_of_deemed_high_percent": implied / deemed.low_billion_btu * 100,
    },
)
print(f"wrote {written.relative_to(PATHS.root).as_posix()}")

# %% [markdown]
# ---
# ## Closing
#
# **Finding:** the effect is large, consistently signed, and does not reach
# conventional significance on the pre-registered test statistic.
#
# **The headline estimate is 38.3% avoided industrial electricity**, an annual
# gap of about 44,000 billion Btu, on the specification registered in notebook
# `03`. It is not the elaborated specification, and that is a decision this
# notebook made and recorded rather than one it inherited.
#
# **ADR-0005's elaboration was tried and failed its specification test.**
# Adding seven structural predictors and fitting `V` produced a worse baseline
# fit at every search budget, collapsed `V` onto a single predictor while
# leaving Washington's electro-intensity two standard deviations from its
# counterfactual's, made Maine the largest donor for Washington at 28%, and
# returned an answer spanning ten points depending on how many times the
# optimiser was restarted. Which predictor `V` selected also changed with the
# search budget, so the quantity the method advertises as estimated was a
# property of the optimiser. The ADR stands as a record of what was tried.
#
# It is worth recording the one thing that went right: at the largest search
# budget the elaborated specification came within one to three points of the
# retained one, so the notebook `03` simplification does not appear to be the
# source of the headline.
#
# **The registered test does not reject.** Washington's RMSPE ratio ranks
# eleventh of forty, p = 0.275. Both reasons are diagnosable. The ratio is
# two-sided, so more than half the units ahead of Washington are there because
# their consumption *rose*, Massachusetts most extremely with a ratio of 23.2
# on minus 25% avoided energy. And the ratio divides by a baseline fit that
# ranks Washington 26th of 40, penalising it for being hard to track.
#
# **The p-value spans 0.025 to 0.275 across four defensible statistics.** On
# avoided energy use Washington is first of forty, the smallest p-value 39
# donors permit. Promoting that number now would be choosing a statistic after
# seeing the answers, so it is reported as diagnosis and the registered result
# stands. The real lesson is that the pre-registration was incomplete: three
# ADRs locked the treatment year, the donor pool and the outcome, and nobody
# registered the test statistic, which turned out to move the p-value by an
# order of magnitude.
#
# **What does support the effect** is not the permutation test. It is that
# backdating the intervention into quiet periods manufactures effects of at
# most 13%, so 38% is roughly three times the noise this design generates; that
# Washington's is the largest avoided energy use of all forty units; and that
# an engineering calculation using no counterfactual at all accounts for 71% to
# 93% of the measured gap.
#
# A reader who wanted a single number with a star next to it will not find one
# here. The honest summary is a large, well-signed, externally corroborated
# effect whose formal significance depends on a choice nobody wrote down in
# advance.
#
# **Next:** `06_model_comparison` puts every estimator from notebooks `02`
# through `05` in one table, with the donor pool and the outcome varied
# alongside, and asks the question the whole project exists to answer: how much
# of the spread is the estimator, and how much is the design?
