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
# # 03 The donor pool
#
# **Question this notebook answers:** which states are allowed to build
# Washington's counterfactual, and what does the answer cost?
#
# **Consumes:** `data/processed/panel.parquet` for the registered pool, and the
# raw SEDS extract for the pool ADR-0003 forbids. The panel notebook `01` wrote
# already has the excluded states removed, so measuring what the exclusion
# bought means going back to the source.
#
# **Produces:** the first counterfactual in this project that is built from
# other units rather than from Washington's own history, the measured bias from
# fitting a contaminated pool, and a sensitivity analysis showing which donors
# the estimate actually rests on. Charts in `reports/figures/`.
#
# **Runtime:** Under two minutes.
#
# ---
#
# Notebook `02` ended with a specification rather than a result. Both
# single-unit methods reported large avoided energy use for Washington, both
# passed ASHRAE Guideline 14's fit criteria, and both reported a double-digit
# median avoided energy use when applied to 39 states where the true effect is zero. The
# missing ingredient was a comparison group.
#
# This notebook supplies one. That immediately raises a question that Option C
# never has to ask, because Option C has no comparison group: **who counts as a
# valid control?**
#
# The answer is pre-registered. ADR-0003 fixed the exclusion list before any
# estimate existed. This notebook does not revisit that decision. It tests it,
# reports what it was worth, and reports honestly where it did not bind and
# where it missed.

# %%
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from mvbaseline.config import (
    ANTICIPATION_YEARS,
    CONTAMINATED_DONORS,
    OUTCOME_MSN,
    PATHS,
    REPORTING_END,
    REPORTING_START,
    SECONDARY_OUTCOME_MSN,
    TREATMENT_YEAR,
)
from mvbaseline.engineering import engineering_nra
from mvbaseline.inference import placebo_in_space, variant_row
from mvbaseline.panel import baseline_years
from mvbaseline.plotting import PALETTE, set_style
from mvbaseline.results import write_results
from mvbaseline.seds import load_seds, select_series
from mvbaseline.synth import fit_synthetic_control

PATHS.ensure()
set_style()

pre = list(baseline_years())
post = list(range(REPORTING_START, REPORTING_END + 1))


def wide_frame(msn: str) -> pd.DataFrame:
    """Every state SEDS reports, including the ones ADR-0003 excludes."""
    frame = select_series(load_seds(), msn)
    matrix = frame.pivot_table(index="year", columns="state", values="value")
    return matrix.drop(columns=[c for c in ("US", "DC") if c in matrix.columns])


levels = wide_frame(OUTCOME_MSN)
every_state = [s for s in levels.columns if s != "WA"]
registered = [s for s in every_state if s not in CONTAMINATED_DONORS]

# Each state's own move in the treatment year, used throughout to ask whether a
# donor was hit by something of its own.
own_move = ((levels.loc[TREATMENT_YEAR] / levels.loc[TREATMENT_YEAR - 1]) - 1) * 100

print(f"baseline {pre[0]} to {pre[-1]} ({len(pre)} years, {ANTICIPATION_YEARS} withheld)")
print(f"reporting {post[0]} to {post[-1]}")
print(f"donors in SEDS: {len(every_state)}   donors ADR-0003 permits: {len(registered)}")

# %% [markdown]
# ## The assumption nobody writes down
#
# Every method from here on builds Washington's baseline out of other states.
# All of them need the same thing to be true: **a control state's outcome must
# not be affected by the treatment applied to Washington, or by whatever caused
# it.** In the causal inference literature this is the no-interference half of
# the stable unit treatment value assumption, usually shortened to SUTVA.
#
# M&V has the same idea under different names. When savings measured at a
# treated site leak into an untreated comparison site, evaluators call it
# **spillover**. When the comparison group would have acted anyway, they call it
# **free ridership**. Both are adjustments from *gross* savings to *net*
# savings, and the ratio between them is the **net-to-gross ratio**. A
# programme evaluator computing net-to-gross and an econometrician worrying
# about SUTVA are doing the same job with different vocabulary. Recognising
# that is most of the value of putting the two fields next to each other.
#
# Here the assumption is in obvious trouble. The 2000 and 2001 Western energy
# crisis was regional, not local. Columbia Falls Aluminum in Montana and the
# Oregon smelters at Troutdale and The Dalles curtailed in the same months as
# the Washington plants, under the same Bonneville Power Administration
# contracts, for the same reason.
#
# So Oregon and Montana are simultaneously the states most similar to
# Washington and among the most heavily treated units in the sample. That
# combination is what makes the problem nasty. An optimiser told to minimise
# pre-treatment distance will reach for exactly the units that invalidate the
# comparison.

# %% [markdown]
# ## The mechanism, on data where the answer is known
#
# Before touching Washington, it is worth seeing the failure on a panel small
# enough to hold in your head. Three units. `TREATED` drops 40% after
# treatment. `TWIN` tracks it closely before treatment **and drops with it**,
# because the same shock hit both. `CLEAN` is a valid control that stays on
# trend.

# %%
demo_years = list(range(1980, 2011))
demo_post = [y for y in demo_years if y >= 2001]
wobble = np.array([(-1) ** i * 4 for i in range(len(demo_years))])
trend = np.array([100 + 3 * i for i in range(len(demo_years))], dtype=float)

near = trend + wobble
far = trend - wobble
hit = np.where(np.isin(demo_years, demo_post), near * 0.6, near)

demo = pd.DataFrame(
    {"TREATED": hit, "TWIN": hit.copy(), "CLEAN": far},
    index=pd.Index(demo_years, name="year"),
)
demo_pre = [y for y in demo_years if y < 2001]

with_twin = fit_synthetic_control(demo, "TREATED", ["TWIN", "CLEAN"], demo_pre, demo_post)
without_twin = fit_synthetic_control(demo, "TREATED", ["CLEAN"], demo_pre, demo_post)

pd.DataFrame(
    {
        "pre-treatment RMSPE": [with_twin.pre_rmspe, without_twin.pre_rmspe],
        "reported avoided %": [with_twin.avoided_percent, without_twin.avoided_percent],
        "weight on TWIN": [with_twin.weights.get("TWIN", 0.0), 0.0],
    },
    index=["contaminated pool", "clean pool"],
).round(3)

# %% [markdown]
# The contaminated pool reports **no effect at all**, on a baseline fit that is
# not merely acceptable but *perfect*, and better than the clean pool's. The
# true effect is 40% and the clean pool recovers it.
#
# This is the part worth sitting with. Every diagnostic an analyst would
# normally reach for points the wrong way. The contaminated specification has
# the lower pre-treatment error, the tighter fit, the more convincing chart. It
# is wrong precisely because it fits so well, since what it is fitting is
# another copy of the treatment.
#
# Notebook `02` made the same point about Guideline 14: fit statistics validate
# the baseline period, and are silent about the reporting period. Here the
# silence is not merely unhelpful. It is actively misleading.

# %% [markdown]
# ## The method
#
# The estimator is a synthetic control, following Abadie, Diamond and
# Hainmueller (2010). Washington's counterfactual is a weighted average of
# donor states, with weights chosen to track Washington over the baseline
# period, non-negative, and summing to one.
#
# It is still a whole-unit adjusted baseline, but where the adjustment comes
# from takes it outside ordinary Option C practice and into programme impact
# evaluation. Option C extrapolates the site's own history, which notebook
# `02` showed drifting whenever the wider trend breaks. A synthetic control
# assembles the baseline from comparable sites that lived through the same
# period, so a shock common to everyone is absorbed by the comparison rather
# than charged to the intervention.
#
# Two details are stated rather than buried. The weights are fitted on the
# pre-treatment outcome path only, with each baseline year weighted equally,
# which is the simplified variant appropriate to a long outcome history.
# Adding economic predictors is notebook `05`'s job under its own ADR. And the
# simplex constraint, non-negative weights summing to one, forbids
# extrapolation: the synthetic control can never be more extreme than the
# donors it is built from. That is a real restriction and it matters below.

# %%
fit = fit_synthetic_control(levels, "WA", registered, pre, post)

print(f"pre-treatment RMSPE : {fit.pre_rmspe:,.0f} billion Btu")
print(f"  as a share of WA's baseline level: {fit.pre_rmspe / levels.loc[pre, 'WA'].mean():.1%}")
print(f"post-treatment RMSPE: {fit.post_rmspe:,.0f} billion Btu")
print(f"RMSPE ratio         : {fit.rmspe_ratio:.2f}")
print(f"avoided energy use  : {fit.avoided_percent:.1f}%")
print(f"mean annual gap     : {fit.att:,.0f} billion Btu")
print("\ndonor weights:")
fit.weights[fit.weights > 0].to_frame().round(3)

# %% [markdown]
# The pre-treatment error is about 7% of Washington's baseline level, which is
# a fit worth having but not a perfect one, and the RMSPE ratio is over six.
# That ratio is the test statistic Abadie's inference uses, and it means
# nothing on its own: notebook `05` has to compare it against the same ratio
# computed for every donor before it becomes evidence. A large ratio for
# Washington alone is a number, not a finding.

# %%
fig, (ax, ax_gap) = plt.subplots(
    2, 1, figsize=(9, 7), sharex=True, height_ratios=[2.2, 1], constrained_layout=True
)

for axis in (ax, ax_gap):
    axis.axvspan(pre[0], pre[-1], color=PALETTE["baseline"], zorder=0)
    axis.axvspan(post[0], post[-1], color=PALETTE["reporting"], zorder=0)
    axis.axvline(TREATMENT_YEAR, color=PALETTE["reference_line"], lw=1, ls=":", zorder=1)

ax.plot(fit.treated.index, fit.treated / 1000, color=PALETTE["treated"], lw=2.2, label="Washington")
ax.plot(
    fit.synthetic.index,
    fit.synthetic / 1000,
    color=PALETTE["synthetic"],
    lw=2.2,
    ls="--",
    label="synthetic Washington",
)
ax.set_ylabel("industrial electricity\n(trillion Btu)")
ax.set_title(
    f"Washington used {fit.avoided_percent:.0f}% less than its synthetic control, "
    f"{post[0]} to {post[-1]}"
)
ax.legend(loc="lower left")

gap = fit.gaps / 1000
ax_gap.axhline(0, color=PALETTE["reference_line"], lw=1)
ax_gap.fill_between(gap.index, 0, gap, color=PALETTE["treated"], alpha=0.35)
ax_gap.plot(gap.index, gap, color=PALETTE["treated"], lw=1.6)
ax_gap.set_ylabel("gap\n(trillion Btu)")
ax_gap.set_xlabel("year")
ax_gap.set_xlim(pre[0], post[-1])

for label, year in (("baseline", pre[len(pre) // 2]), ("reporting", 2005)):
    ax.annotate(
        label,
        xy=(year, ax.get_ylim()[1]),
        xytext=(0, -12),
        textcoords="offset points",
        ha="center",
        color=PALETTE["neutral"],
        fontsize=9,
    )

# The unshaded sliver between the two periods is the withheld anticipation
# year. ADR-0002 excludes 2000 from both the baseline and the reporting period
# because the curtailment was announced and partly acted on before it began.
ax.annotate(
    f"{ANTICIPATION_YEARS[0]} withheld\n(anticipation)",
    xy=(ANTICIPATION_YEARS[0], ax.get_ylim()[0]),
    xytext=(-4, 34),
    textcoords="offset points",
    ha="right",
    fontsize=8.5,
    color=PALETTE["neutral"],
)

fig.savefig(PATHS.figures / "donor_pool_synthetic_path.png", dpi=200)
plt.show()

# %% [markdown]
# ## What the exclusion rule was worth
#
# ADR-0003 predicted that an unrestricted optimiser would load weight onto
# Oregon, Montana, Idaho and California, absorbing part of the treatment into
# the counterfactual and biasing the estimate toward zero. That prediction is
# now testable. Three pools, same estimator, same data.

# %%
pools = {
    "unrestricted, every state": every_state,
    "smelter states removed only": [s for s in every_state if s not in ("OR", "MT", "ID")],
    "registered pool, ADR-0003": registered,
}

comparison = []
for label, pool in pools.items():
    candidate = fit_synthetic_control(levels, "WA", pool, pre, post)
    weights = candidate.weights
    comparison.append(
        {
            "pool": label,
            "donors": len(pool),
            "donors used": int((weights > 0).sum()),
            "pre RMSPE": candidate.pre_rmspe,
            "avoided %": candidate.avoided_percent,
            "weight on excluded states": weights[
                [s for s in weights.index if s in CONTAMINATED_DONORS]
            ].sum(),
        }
    )
level_comparison = pd.DataFrame(comparison).set_index("pool").round(3)
unrestricted = fit_synthetic_control(levels, "WA", every_state, pre, post)
relative_size = levels.loc[pre].mean() / levels.loc[pre, "WA"].mean() * 100
print(
    "baseline-mean industrial electricity, % of Washington's:",
    relative_size[["OR", "MT", "ID", "MD"]].round(0).to_dict(),
)
level_comparison

# %% [markdown]
# **The prediction was largely wrong, and it is worth being precise about how.**
#
# Removing the three smelter states changes nothing whatsoever. Not a little:
# nothing, to the three decimal places shown. Oregon, Montana and Idaho receive zero
# weight even when they are fully eligible. The whole registered exclusion
# moves the estimate by under two percentage points, and all of that comes from
# California.
#
# The obvious explanation is that the near neighbours are too small. Oregon
# runs at 41% of Washington's industrial load, Montana at 18%, Idaho at 21%,
# and a convex combination cannot exceed its donors. That explanation is wrong,
# and the registered fit itself refutes it: Maryland runs at 42% of
# Washington's load, essentially Oregon's size, and carries the second largest
# weight in the counterfactual. Small donors are perfectly usable. The
# optimiser pairs them with large ones.
#
# The real question is what each excluded state would *add*. Put each one back
# into the registered pool, one at a time, and measure how much the baseline
# fit improves.

# %%
baseline_level = levels.loc[pre].mean()
wa_level = baseline_level["WA"]

marginal = []
for state in CONTAMINATED_DONORS:
    augmented = fit_synthetic_control(levels, "WA", [*registered, state], pre, post)
    marginal.append(
        {
            "state": state,
            "level, % of WA": baseline_level[state] / wa_level * 100,
            "pre-RMSPE improvement": fit.pre_rmspe - augmented.pre_rmspe,
            "weight it receives": augmented.weights.get(state, 0.0),
        }
    )
marginal_value = pd.DataFrame(marginal).set_index("state").round(3)
print(f"registered pool pre-RMSPE: {fit.pre_rmspe:,.1f} billion Btu")
marginal_value

# %% [markdown]
# Nine of the ten excluded states improve the fit by **nothing at all**, and
# take no weight when offered it. They are not ineligible. They are
# *redundant*: the 39 permitted states already span everything Oregon, Montana
# and Idaho could contribute. California improves the fit by 43 billion Btu,
# which is 0.6% of an error of 7,580, and that near-invisible improvement is
# the entire 1.7 point movement in the headline.
#
# Redundancy on this scale has a cause, and it is the most important structural
# fact in this notebook.

# %%
print(f"donors offered to the optimiser: {len(registered)}")
print(f"baseline observations to fit them on: {len(pre)}")
print(f"parameters per observation: {len(registered) / len(pre):.2f}")

# %% [markdown]
# **There are more donors than there are baseline years.** Thirty annual
# observations, thirty-nine free weights. The least squares problem is
# underdetermined before the simplex constraint is applied, and the constraint
# narrows the solution set without making it a single point.
#
# The consequence is that the fitted weights are not identified by the data.
# Many different convex combinations reproduce Washington's baseline about
# equally well, and nothing in the baseline period can choose between them.
# `tests/test_synth.py` asserts this as a property on a panel built to have it.
# The consequence on the real panel is measurable: drop one donor, watch the
# baseline fit barely move, and watch the reporting-period answer move a great
# deal.

# %%
leave_one_out = []
carrying = fit.weights[fit.weights > 0.001]
for state in carrying.index:
    dropped = fit_synthetic_control(levels, "WA", [d for d in registered if d != state], pre, post)
    leave_one_out.append(
        {
            "donor dropped": state,
            "weight": carrying[state],
            f"own {TREATMENT_YEAR} change, %": own_move[state],
            "pre-RMSPE worsens by, %": (dropped.pre_rmspe / fit.pre_rmspe - 1) * 100,
            "avoided % without it": dropped.avoided_percent,
            "shift, pp": dropped.avoided_percent - fit.avoided_percent,
        }
    )
sensitivity = pd.DataFrame(leave_one_out).set_index("donor dropped").round(2)
sensitivity

# %% [markdown]
# Removing Maryland makes the baseline fit **2.1% worse** and moves the
# headline estimate by **8.5 percentage points**. Removing Pennsylvania costs
# 1.5% of fit and 7.8 points of answer. On any fit criterion an analyst would
# apply, including Guideline 14's, these specifications are
# indistinguishable. They disagree about the thing the study exists to measure
# by more than a fifth of the estimate.
#
# The full leave-one-out range spans nearly twelve percentage points, and no
# member of it can be rejected on the evidence of the baseline period.

# %%
fig, ax = plt.subplots(figsize=(9, 5), constrained_layout=True)

ordered = sensitivity.sort_values("shift, pp")
positions = np.arange(len(ordered))
ax.axhline(0, color=PALETTE["reference_line"], lw=1.2, ls="--")
ax.scatter(
    ordered["pre-RMSPE worsens by, %"],
    ordered["shift, pp"],
    s=150,
    color=PALETTE["emphasis"],
    zorder=3,
)
for state, row in ordered.iterrows():
    ax.annotate(
        f"{state}",
        xy=(row["pre-RMSPE worsens by, %"], row["shift, pp"]),
        xytext=(9, -3),
        textcoords="offset points",
        fontsize=10,
        color=PALETTE["neutral"],
    )
ax.set_xlim(-0.4, 7.4)
ax.set_xlabel("cost in baseline fit when this donor is removed (% worse pre-RMSPE)")
ax.set_ylabel("change in the headline\nestimate (percentage points)")
ax.set_title("Two percent of baseline fit separates specifications that disagree by eleven points")
fig.savefig(PATHS.figures / "donor_pool_identification.png", dpi=200)
plt.show()

# %% [markdown]
# Every point on that chart is a defensible specification. The horizontal
# spread is what a fit statistic can see, and it spans about six percent. The
# vertical spread is what the study reports, and it spans nearly twelve
# percentage points. A reader shown only the winning specification, with its
# weights and its 6.9% baseline error, would have no way to recover this
# picture.
#
# This also explains why ADR-0003's prediction failed. The rule was written
# as though the optimiser would be drawn to the contaminated states by their
# similarity. Under level matching it is not drawn to them by anything, because
# it does not need them. The contamination risk is real, but it travels through
# a different route than the ADR anticipated, and that route is visible only
# once the matching metric changes.


# %% [markdown]
# ## Make the match scale free and the rule starts to bind
#
# The result above is an artefact of matching on levels. That is a defensible
# choice and it is the one this project registered, but it is not the only one
# an analyst would make. A very common alternative is to index each unit to its
# own baseline mean and match on shape, which removes scale from the problem
# entirely and lets a small state serve as a donor for a large one.
#
# Under that specification the near neighbours become eligible, and ADR-0003
# earns its keep.

# %%
indexed = levels / levels.loc[pre].mean()

scale_free = []
for label, pool in (
    ("unrestricted, every state", every_state),
    ("registered pool, ADR-0003", registered),
):
    candidate = fit_synthetic_control(indexed, "WA", pool, pre, post)
    weights = candidate.weights
    scale_free.append(
        {
            "pool": label,
            "pre RMSPE, index units": candidate.pre_rmspe,
            "avoided %": candidate.avoided_percent,
            "weight on excluded states": weights[
                [s for s in weights.index if s in CONTAMINATED_DONORS]
            ].sum(),
        }
    )
index_comparison = pd.DataFrame(scale_free).set_index("pool").round(4)
index_comparison

# %%
index_unrestricted = fit_synthetic_control(indexed, "WA", every_state, pre, post)
index_registered = fit_synthetic_control(indexed, "WA", registered, pre, post)

chosen = index_unrestricted.weights[index_unrestricted.weights > 0.01]
pd.DataFrame(
    {
        "weight": chosen,
        f"own {TREATMENT_YEAR} change, %": own_move[chosen.index],
        "excluded by ADR-0003": [s in CONTAMINATED_DONORS for s in chosen.index],
    }
).round(3)

# %% [markdown]
# Forty percent of the counterfactual is now built from states ADR-0003
# forbids, and the largest single donor is Montana, which lost 48.7% of its
# industrial electricity in 2001. Washington lost 45.4%. **Montana is not a
# control. On this outcome it is more treated than the treated unit.**
#
# Building 18% of Washington's counterfactual out of Montana means asking what
# Washington would have done had the shock not happened, and answering with a
# state where the shock did happen. The estimate falls from 43.1% to 38.8%,
# biased toward zero exactly as ADR-0003 said it would be. And once again the
# contaminated pool has the *lower* pre-treatment error, so nothing in the
# diagnostics flags it.

# %%
fig, ax = plt.subplots(figsize=(8.5, 5), constrained_layout=True)

metrics = [
    "level matching\n(registered specification)",
    "scale-free matching\n(indexed to baseline mean)",
]
unrestricted_values = [
    unrestricted.avoided_percent,
    index_unrestricted.avoided_percent,
]
registered_values = [fit.avoided_percent, index_registered.avoided_percent]
excluded_weight = [
    unrestricted.weights[[s for s in unrestricted.weights.index if s in CONTAMINATED_DONORS]].sum(),
    index_unrestricted.weights[
        [s for s in index_unrestricted.weights.index if s in CONTAMINATED_DONORS]
    ].sum(),
]

positions = np.arange(len(metrics))
for i, (low, high) in enumerate(zip(unrestricted_values, registered_values, strict=True)):
    ax.plot([i, i], [low, high], color=PALETTE["neutral"], lw=1.2, zorder=1)
ax.scatter(
    positions,
    unrestricted_values,
    s=110,
    color=PALETTE["treated"],
    zorder=2,
    label="unrestricted pool",
)
ax.scatter(
    positions,
    registered_values,
    s=110,
    color=PALETTE["synthetic"],
    zorder=2,
    label="registered pool",
)

for i, (low, high, weight) in enumerate(
    zip(unrestricted_values, registered_values, excluded_weight, strict=True)
):
    ax.annotate(
        f"{high - low:+.1f} pp\n{weight:.0%} of the counterfactual\nwas contaminated",
        xy=(i, (low + high) / 2),
        xytext=(14, 0),
        textcoords="offset points",
        va="center",
        fontsize=9,
        color=PALETTE["neutral"],
    )

ax.set_xticks(positions)
ax.set_xticklabels(metrics)
ax.set_xlim(-0.4, 1.75)
ax.set_ylabel("avoided energy use (%)")
ax.set_title("The exclusion rule is nearly free under level matching and worth 4 points without it")
ax.legend(loc="upper left")
fig.savefig(PATHS.figures / "donor_pool_bias.png", dpi=200)
plt.show()

# %% [markdown]
# ## The contamination the rule kept
#
# ADR-0003 drew its boundary on the Western Interconnection, because the
# wholesale market is what transmitted the shock. Drawing the line on a
# mechanism is what makes the rule defensible. It is also why the rule cannot
# catch a state that fell for an unrelated reason.
#
# Notebook `01` already found one. Minnesota lost 28.0% of its industrial
# electricity in 2001, on its own account, nowhere near the Western
# Interconnection. Minnesota is in the registered pool, and it carries 19% of
# the counterfactual.

# %%
sensitivity.sort_values(f"own {TREATMENT_YEAR} change, %")

# %% [markdown]
# Read the table by the treatment-year column rather than by weight. The two
# donors that fell on their own account, Minnesota at 28.0% and Ohio at 12.1%,
# are the two whose removal *raises* the estimate. That is the ADR-0003 failure
# mode exactly: a donor that fell for its own reasons drags the counterfactual
# down, narrows the gap, and understates avoided energy use. Together they cost
# about 4.7 points, more than the entire Western Interconnection exclusion buys
# under the registered specification.
#
# The other donors in the table did nothing unusual in 2001, and they do not
# move the estimate one way. New York's removal raises it too. Texas, Maryland
# and Pennsylvania move it the other way and by more. Maryland rose 1.1% and
# Pennsylvania rose 4.3%, and they are the two largest sensitivities in the
# table. Their influence is
# not contamination at all. It is the non-identification from the previous
# section.
#
# So the donor pool matters twice over, for two unrelated reasons, and the
# larger of the two has nothing to do with the shock. Pre-registration means
# reporting that Minnesota slipped through rather than quietly adding it to the
# exclusion list now that the estimate is known. Changing the rule after seeing
# the answer would forfeit everything the rule was for.
#
# ## The second outcome
#
# The repo carries both outcome series everywhere, because they disagree by
# roughly a factor of two and reporting only the larger one would be choosing
# the flattering number. `ESICB` is industrial electricity, the series the
# argument is about. `TEICB` is total industrial energy across all fuels, in
# which electricity is one component diluted by natural gas and petroleum.

# %%
both_outcomes = []
for msn in (OUTCOME_MSN, SECONDARY_OUTCOME_MSN):
    frame = wide_frame(msn)
    scaled = frame / frame.loc[pre].mean()
    for metric_label, matrix in (("level", frame), ("scale-free", scaled)):
        unres = fit_synthetic_control(matrix, "WA", every_state, pre, post)
        reg = fit_synthetic_control(matrix, "WA", registered, pre, post)
        both_outcomes.append(
            {
                "outcome": msn,
                "matching": metric_label,
                "unrestricted %": unres.avoided_percent,
                "registered %": reg.avoided_percent,
                "bias from contamination, pp": reg.avoided_percent - unres.avoided_percent,
            }
        )
outcome_table = pd.DataFrame(both_outcomes).round(2)
outcome_table

# %% [markdown]
# The direction is identical in all four rows. The contaminated pool always
# reports the smaller effect, and the penalty always grows once matching is
# made scale free. Total industrial energy shows a smaller effect than
# electricity alone, which is expected: aluminium smelting is an electrolytic
# process, so the shock landed on the electricity component and is diluted in a
# total that also carries natural gas and petroleum.
#
# What is not expected is the size. On total industrial energy the exclusion
# rule is worth 5.6 points under level matching and **15.2 points** under
# scale-free matching, against 1.7 and 4.3 for electricity. The same rule,
# applied to the same states, is nearly free on one outcome and decisive on the
# other. Anyone reading only the electricity row would conclude the donor-pool
# decision was a formality.
#
# So the cost of the exclusion rule depends on which outcome series is read.
# That is a warning about how easily it could be missed: the registered
# outcome is the one where the rule looks cheapest. Notebook `06` returns to
# how large this lever is next to the estimator choice.

# %% [markdown]
# ## Placebo tests for every variant
#
# Every synthetic control fitted in this notebook is a variant of the
# registered one: a different donor pool, a different matching metric, the
# second outcome, or one donor left out. Each gets the placebo test notebook
# `05` applies to the registered fit, decided before the results were seen:
# refit with each donor standing in as the treated state, Washington left out
# of every placebo's pool, and rank Washington. The registered statistic for
# notebooks `00` to `06` is the unsigned RMSPE ratio; the rank on avoided
# energy use is beside it as diagnosis.

# %%
variants = {}
for msn in (OUTCOME_MSN, SECONDARY_OUTCOME_MSN):
    frame = wide_frame(msn)
    scaled = frame / frame.loc[pre].mean()
    for metric_label, matrix in (("level", frame), ("scale-free", scaled)):
        for pool_label, pool in (
            ("registered pool", registered),
            ("unrestricted pool", every_state),
        ):
            variants[f"{msn}, {metric_label}, {pool_label}"] = (matrix, pool)
variants[f"{OUTCOME_MSN}, level, smelter states removed only"] = (
    levels,
    pools["smelter states removed only"],
)
for row in leave_one_out:
    dropped = row["donor dropped"]
    variants[f"{OUTCOME_MSN}, level, without {dropped}"] = (
        levels,
        [d for d in registered if d != dropped],
    )

variant_tests = pd.DataFrame(
    [
        variant_row(label, placebo_in_space(matrix, "WA", pool, pre, post))
        for label, (matrix, pool) in variants.items()
    ]
).set_index("variant")
variant_tests.round(3)

# %% [markdown]
# **No variant rejects on the registered statistic, and almost every one is
# extreme on avoided energy use.** Across all 14 variants the registered
# p-value runs from 0.175 to 0.385, so the choice of pool, metric, outcome or
# dropped donor never turns the registered test into a rejection. Notebook `05`
# diagnoses why: the unsigned ratio penalises Washington's mediocre baseline
# fit and rewards placebo states whose use rose.
#
# On avoided energy use the industrial electricity variants put Washington
# first or near it, at or close to the floor. The total industrial energy
# variants are weaker, at 0.05 to 0.12, which is the second outcome's smaller
# effect showing through. Dropping Pennsylvania or Maryland, the two largest
# weights, is the one change on electricity that moves Washington off the top
# of the avoided-energy ranking, to second.

# %% [markdown]
# ## Reconciling against the engineering estimate
#
# Notebook `02` built the one quantity in this project that depends on no donor
# pool and no counterfactual: a bottom-up non-routine adjustment from smelter
# capacity and published specific energy consumption. Every statistical
# estimate has to be checked against it, because a statistical estimate far
# above the engineering ceiling is claiming avoided energy use that no physical plant
# stopped consuming.

# %%
deemed = engineering_nra()
implied = -fit.att
# `share_of` reports the deemed load as a percentage of an observed change, so
# a value above 100 means the engineering figure is the larger of the two.
deemed_vs_gap_low, deemed_vs_gap_high = deemed.share_of(implied)

pd.Series(
    {
        "engineering NRA, low (billion Btu/yr)": deemed.low_billion_btu,
        "engineering NRA, high (billion Btu/yr)": deemed.high_billion_btu,
        "synthetic control mean annual gap (billion Btu/yr)": implied,
        "deemed load as % of the measured gap, low": deemed_vs_gap_low,
        "deemed load as % of the measured gap, high": deemed_vs_gap_high,
        "measured gap as % of deemed load, high end": implied / deemed.low_billion_btu * 100,
        "measured gap as % of deemed load, low end": implied / deemed.high_billion_btu * 100,
    }
).round(1)

# %% [markdown]
# The measured gap falls below the engineering range at both ends. It accounts
# for 93% of the deemed smelter load at the efficient end of the specific
# energy band and 71% at the inefficient end. Equivalently, the deemed load is
# 107% to 140% of the gap the synthetic control measures.
#
# That is the reassuring direction, and it is worth being clear about why.
# Had the statistical estimate exceeded the deemed load, it would be crediting
# the curtailment with more energy than the curtailed plants ever consumed,
# and it would have to be wrong no matter how good the fit looked. The
# engineering figure is a ceiling and the estimate sits under it.
#
# The two are not the same quantity and should not be expected to match. The
# engineering figure is *deemed* savings, a nameplate calculation of what the
# shuttered capacity would have drawn at full utilisation for a full year. The
# synthetic control gap is *measured* avoided energy use across the whole
# state, averaged over ten years, net of everything else that moved. The
# shortfall is what you would expect if the smelters were not all running flat
# out before 2001, if part of the load had already gone in 2000, which the
# design withholds as an anticipation year, and if other Washington industry
# grew over the reporting decade and offset some of the fall.
#
# Agreement within roughly 30%, from two calculations that share no inputs, is
# the strongest evidence so far that the effect is real and approximately this
# size. It is not a validation of the point estimate, and notebook `06` should
# not treat it as one.

# %% [markdown]
# The alternatives this notebook examined, written to
# `reports/results_donor_pool.json` so notebook `06` can rank every design
# lever on one measure without retyping a number.

# %%
written = write_results(
    "donor_pool",
    {
        "registered_avoided_percent": fit.avoided_percent,
        "scale_free_avoided_percent": index_registered.avoided_percent,
        **{f"loo_{row['donor dropped']}": row["avoided % without it"] for row in leave_one_out},
    },
)
print(f"wrote {written.relative_to(PATHS.root).as_posix()}")

# %% [markdown]
# ---
# ## Closing
#
# **Finding:** the pre-registered donor pool was worth less than expected on
# the registered specification and more than expected on a plausible
# alternative, and neither is the largest source of uncertainty.
#
# ADR-0003 excluded Oregon, Montana, Idaho, California and the rest of the
# Western Interconnection on the argument that the same shock hit them, so
# using them as controls would absorb the treatment into the counterfactual.
# The argument is correct. Montana lost 48.7% of its industrial electricity in
# 2001, more than Washington's 45.4%, which makes it a treated unit wearing a
# control's label.
#
# But under level matching the rule does almost no work, and not for the reason
# it is tempting to give. The near neighbours are not too small to use:
# Maryland is Oregon's size and carries the second largest weight. They are
# redundant. Offered back to the optimiser one at a time, nine of the ten
# excluded states improve the baseline fit by exactly nothing, because 39
# donors fitted on 30 annual observations already span whatever they would
# contribute. Removing them changes the estimate by zero. The full exclusion is
# worth 1.7 points, all of it California, whose contribution to the fit is
# itself under 1%.
#
# Index the series to remove scale, which is a specification many analysts
# would choose, and the same rule is worth 4.3 points, with 41% of the
# counterfactual otherwise built from excluded states and Montana its single
# largest donor. The contamination risk ADR-0003 named is real. It travels
# through the choice of matching metric rather than through raw similarity,
# which is not what the ADR anticipated.
#
# Underneath both results is the same structural problem. With more donors than
# baseline years the weights are not identified, so many convex combinations
# fit Washington's baseline about equally well and disagree about the reporting
# period. Removing Maryland costs 2.1% of baseline fit and moves the headline
# 8.5 points. No fit statistic computed on the baseline period can choose
# between those specifications, because the baseline period is exactly where
# they agree.
#
# In both cases the contaminated pool fits the baseline period *better*, as it
# did in the toy panel at the top of this notebook. Notebook `02` found the
# same thing about Guideline 14. The reason never changes: fit is measured over
# the period where the treatment is absent, so a donor that shares the
# treatment improves the fit and corrupts the answer at the same time.
#
# The size of all this depends on which outcome is read. On total industrial
# energy the exclusion rule is worth 5.6 points under level matching and 15.2
# under scale-free matching, against 1.7 and 4.3 for electricity. The
# registered outcome happens to be the one where the rule looks cheapest, which
# is a reminder that carrying both series is not a formality.
#
# The rule also missed. Minnesota fell 28.0% in 2001 for reasons unrelated to
# the Western crisis, sits in the registered pool with 19% of the weight, and
# biases the estimate downward. A rule drawn on a transmission mechanism cannot
# catch a coincidence, and pre-registration means reporting that rather than
# quietly adding Minnesota to the exclusion list now that the estimate is
# known.
#
# The headline estimate is **38.3% avoided industrial electricity**, a mean
# annual gap of 44,189 billion Btu, on a baseline fit of about 7% of
# Washington's level. It sits under the engineering ceiling from notebook `02`,
# accounting for 71% to 93% of the deemed smelter load, which is the direction
# a credible estimate has to fall in.
#
# It is not yet a result. The leave-one-out range spans nearly twelve
# percentage points, wider than any donor-pool decision in this notebook, so a
# point estimate reported without inference would overstate what this data
# supports. Notebook `05` owes this notebook two things: placebo inference that
# uses the donor distribution rather than ignoring it, and a specification that
# does not rest on 39 barely-identified weights.
#
# **Next:** `04_did_and_event_study` builds the comparison group a different
# way, by selecting a single best-matching state and running difference in
# differences against it, then dating the effect with an event study. It shows
# that four defensible matching criteria pick four different states and produce
# four different answers, which is the same non-identification found here
# arriving through a different door.
