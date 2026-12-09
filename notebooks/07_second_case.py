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
# # 07 A second case: does the method work when the effect is small?
#
# **Question this notebook answers:** applied to a real efficiency policy where
# the effect may be zero, does this machinery return an honest answer?
#
# **Consumes:** the raw SEDS extract. The design is registered in
# [ADR-0007](../docs/adr/0007-second-case-design-initiative-937.md) and the test
# statistic in [ADR-0006](../docs/adr/0006-test-statistic-registered-before-the-second-case.md),
# both written before any estimate for this case existed.
#
# **Produces:** an estimate for Washington's Initiative 937, the inference that
# does not reject it, the backdating floor that exceeds it, and the portable
# checklist. Charts in `reports/figures/`.
#
# **Runtime:** Under a minute.
#
# ---
#
# The smelter curtailment was a 45% single-year collapse. Any estimator that
# cannot find it is broken, which makes it a good teaching case and a weak test.
# Real M&V work looks like this notebook instead: a policy that should have
# produced a few percent, a comparison group that is imperfect in a way you
# cannot fix, and a genuine question about whether there is anything there.
#
# **Initiative 937**, the Energy Independence Act, was approved by Washington
# voters in November 2006. It binds electric utilities serving more than 25,000
# customers. From 1 January 2010 each had to set and meet biennial conservation
# acquisition targets. That date, not the 2012 renewable milestone, is what
# fixes this design, and getting it right mattered: the original plan
# (`PLAN.md` in commit `17d69c7`) had assumed 2012, which would have placed
# two treated years inside the baseline.
#
# Everything below was decided before it was run. Where the result is a null,
# it is reported as one.

# %%
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from mvbaseline.config import (
    EIA937_ANTICIPATION_YEARS,
    EIA937_BASELINE_END,
    EIA937_BASELINE_START,
    EIA937_CONTAMINATED_DONORS,
    EIA937_OUTCOME_MSN,
    EIA937_PER_CAPITA_MSN,
    EIA937_SECONDARY_OUTCOME_MSN,
    EIA937_TREATMENT_YEAR,
    PATHS,
)
from mvbaseline.did import (
    drift_adjusted_placebo,
    event_study,
    pairwise_did,
    parallel_trends_slope,
    two_way_fixed_effects,
    two_way_placebo,
)
from mvbaseline.estimators import two_way_fixed_effects_estimator
from mvbaseline.inference import (
    CREDIBILITY_MULTIPLES,
    add_signed_ratio,
    backdate,
    filter_on_pre_fit,
    permutation_p_value,
    placebo_in_space,
    single_comparator_placebos,
    variant_row,
)
from mvbaseline.plotting import PALETTE, set_style
from mvbaseline.results import write_results
from mvbaseline.second_case import (
    baseline_years_937,
    donor_pool_937,
    per_capita,
    reporting_years_937,
)
from mvbaseline.seds import load_seds, select_series
from mvbaseline.synth import fit_synthetic_control

PATHS.ensure()
set_style()

seds = load_seds()


def series(msn: str) -> pd.DataFrame:
    return select_series(seds, msn).pivot_table(index="year", columns="state", values="value")


population = series(EIA937_PER_CAPITA_MSN)
residential = per_capita(series(EIA937_OUTCOME_MSN), population)
commercial = per_capita(series(EIA937_SECONDARY_OUTCOME_MSN), population)

pre = baseline_years_937()
post = reporting_years_937()
donors = donor_pool_937(residential)

print(f"baseline    {pre[0]} to {pre[-1]} ({len(pre)} years)")
print(f"withheld    {EIA937_ANTICIPATION_YEARS} (passed November 2006, binding January 2010)")
print(f"reporting   {post[0]} to {post[-1]} ({len(post)} years)")
print(f"donors      {len(donors)} states with no efficiency standard: {', '.join(donors)}")
print(f"excluded    {len(EIA937_CONTAMINATED_DONORS)} states that adopted one")
print(f"smallest attainable p-value with {len(donors)} donors: {1 / (len(donors) + 1):.3f}")

# %% [markdown]
# ## The donor pool problem is worse here, and it cannot be solved
#
# In the first case the contaminated states were regional and nameable. Oregon
# and Montana shared Washington's shock, so excluding ten states plausibly
# cleaned the pool, and notebook `03` found the exclusion barely mattered
# anyway.
#
# Here roughly half the states adopted comparable efficiency mandates over the
# same period. Excluding them leaves 22, and those 22 are systematically
# different: concentrated in the South, the Plains and the interior West, and
# none of them runs on hydroelectricity to Washington's extent, as the next
# cell shows.
#
# **The pool is cleaner on policy and dirtier on similarity, and both cannot be
# had.** ADR-0007 resolves it toward policy cleanliness and records that the
# resolution is uncomfortable. This notebook has to live with the consequence.
#
# One further limit, stated now rather than discovered later. The exclusion is
# *statutory*. Utilities in states without a mandate still run conservation
# programmes, so what is being estimated is Washington's saving in excess of
# what an unmandated utility does anyway. In programme evaluation terms this is
# a net-to-gross question, and it means a null here does not say conservation
# did not happen. It says the mandate did not visibly add to what was happening
# regardless.

# %% [markdown]
# Hydroelectric supply, measured as hydro's share of each state's total energy
# consumption over the registered baseline (SEDS `HYTCB` over `TETCB`, each a
# single published series).

# %%
hydro_share = (series("HYTCB").loc[pre].sum() / series("TETCB").loc[pre].sum() * 100).rename(
    "hydro, % of total energy"
)
hydro_share[["WA", *donors]].sort_values(ascending=False).head(6).round(1).to_frame()

# %% [markdown]
# ## What the raw series looks like
#
# Before any estimator, the thing every counterfactual method has to contend
# with.

# %%
context = pd.DataFrame(
    {
        "Washington": residential["WA"],
        "donor mean": residential[donors].mean(axis=1),
    }
)
context["gap"] = context["Washington"] - context["donor mean"]
context.loc[[1990, 1995, 2000, 2001, 2002, 2005, 2006, 2010, 2015, 2020, 2024]].round(2)

# %% [markdown]
# **Washington and its donor pool cross over.** In 1990 Washington used 31%
# more residential electricity per head than the average permitted donor, which
# is what cheap hydroelectricity and widespread electric space heating buy. By
# **2002** it used less, eight years before the policy binds, and it has stayed
# below ever since.
#
# That is a twelve-year convergence inside the registered baseline, and it
# is the whole problem of this notebook. Any method that treats the donor
# average as Washington's counterfactual will charge some of it to Initiative
# 937.

# %%
fig, (ax, ax_gap) = plt.subplots(
    2, 1, figsize=(9.5, 6.6), sharex=True, height_ratios=[2.1, 1], constrained_layout=True
)

for axis in (ax, ax_gap):
    axis.axvspan(pre[0], pre[-1], color=PALETTE["baseline"], zorder=0)
    axis.axvspan(post[0], post[-1], color=PALETTE["reporting"], zorder=0)
    axis.axvspan(
        EIA937_ANTICIPATION_YEARS[0] - 0.5,
        EIA937_ANTICIPATION_YEARS[-1] + 0.5,
        color=PALETTE["emphasis"],
        alpha=0.12,
        zorder=0,
    )

window = [y for y in residential.index if 1990 <= y <= 2024]
for donor in donors:
    ax.plot(window, residential.loc[window, donor], color=PALETTE["donor"], lw=0.7, alpha=0.55)
ax.plot(window, residential.loc[window, "WA"], color=PALETTE["treated"], lw=2.6, label="Washington")
ax.plot(
    window,
    residential.loc[window, donors].mean(axis=1),
    color=PALETTE["neutral"],
    lw=2.0,
    ls="--",
    label="donor mean",
)
ax.plot([], [], color=PALETTE["donor"], lw=0.7, label=f"{len(donors)} permitted donors")
ax.set_ylabel("residential electricity\nper head (billion Btu per 1,000)")
ax.legend(loc="upper right", fontsize=9)
ax.set_title("Washington crosses its donor pool in 2002, eight years before the policy binds")

gap = context.loc[window, "gap"]
ax_gap.axhline(0, color=PALETTE["reference_line"], lw=1)
ax_gap.fill_between(window, 0, gap, color=PALETTE["treated"], alpha=0.3)
ax_gap.plot(window, gap, color=PALETTE["treated"], lw=1.8)
ax_gap.annotate(
    "2007 to 2009 withheld",
    xy=(EIA937_ANTICIPATION_YEARS[1], gap.min()),
    xytext=(0, 6),
    textcoords="offset points",
    ha="center",
    fontsize=8.5,
    color=PALETTE["emphasis"],
)
ax_gap.set_ylabel("Washington minus\ndonor mean")
ax_gap.set_xlabel("year")
fig.savefig(PATHS.figures / "second_case_context.png", dpi=200)
plt.show()

# %% [markdown]
# ## Three estimates, spanning forty points and straddling zero
#
# The convergence is not a nuisance to be mentioned. It decides the answer.

# %%
synthetic = fit_synthetic_control(residential, "WA", donors, pre, post)
panel = two_way_fixed_effects(residential, "WA", donors, pre, post)

event_window = [y for y in residential.index if 1990 <= y <= 2024]
coefficients = event_study(residential, "WA", donors, event_window, EIA937_BASELINE_END)
slope, r_squared = parallel_trends_slope(coefficients, pre)
drift = slope * (np.mean(post) - np.mean(pre))
drift_adjusted = (1 - np.exp(panel.coefficient - drift)) * 100

estimates = pd.Series(
    {
        "two-way fixed effects": panel.avoided_percent,
        "synthetic control": synthetic.avoided_percent,
        "two-way fixed effects, drift adjusted": drift_adjusted,
    },
    name="avoided energy use, %",
)
print(f"pre-treatment trend: {slope * 100:+.2f} log points per year, r-squared {r_squared:.2f}")
print(f"cumulated over the {len(pre)}-year baseline: {slope * len(pre) * 100:+.1f} log points")
print(f"spread across the three: {estimates.max() - estimates.min():.1f} points")
estimates.round(2).to_frame()

# %% [markdown]
# **A forty point range, and it crosses zero.** Same data, same donor pool,
# same periods. The only thing that changes is what each method does with a
# pre-trend that fits a straight line with an r-squared of 0.96.
#
# Two-way fixed effects ignores it and reports a 19% saving, essentially all of
# which is seventeen years of convergence arriving on schedule. The synthetic
# control weights donors to reproduce Washington's baseline path, absorbs most
# of the convergence into the counterfactual, and reports 3%. Extrapolating the
# pre-trend forward, which is what an analyst who noticed the convergence and
# corrected for it naively would do, says Washington should have converged
# *further* than it did and reports a 21% **increase**.
#
# Notebook `04` found the same three-way disagreement on the smelter case,
# where it spanned eleven points and all three agreed on the sign. Here it
# spans forty and does not.

# %% [markdown]
# ## The event study says the convergence stopped, and when
#
# The estimates above disagree because they extrapolate differently. The event
# study shows what actually happened, and it is more informative than any of
# them.

# %%
coefficients.loc[[1990, 1995, 2000, 2006, 2010, 2015, 2020, 2024]].to_frame().assign(
    percent=lambda frame: (np.exp(frame["coefficient"]) - 1) * 100
).round(3)

# %% [markdown]
# The single fitted line hides a break, so fit it on sub-windows instead.

# %%
segments = []
for start, end, label in (
    (1990, 2001, "early baseline"),
    (2002, 2009, "late baseline and withheld years"),
    (2010, 2024, "reporting period"),
    (1990, 2006, "the whole registered baseline"),
):
    window_slope, window_r2 = parallel_trends_slope(
        coefficients, [y for y in range(start, end + 1)]
    )
    segments.append(
        {
            "window": f"{start}-{end}",
            "what it is": label,
            "slope, log points/yr": window_slope * 100,
            "r-squared": window_r2,
        }
    )
step = float((coefficients.diff() * 100).loc[2010])
rebound = float((coefficients.diff() * 100).loc[2011])
after = float((coefficients.diff() * 100).loc[2011:2024].mean())
print(f"single-year step into 2010: {step:+.1f} log points")
print(f"the following year:         {rebound:+.1f} log points")
print(f"mean annual change 2011 to 2024: {after:+.2f} log points")
pd.DataFrame(segments).set_index("window").round(3)

# %% [markdown]
# **The convergence stopped in 2002, eight years before the policy binds.** It
# ran at 2.09 log points a year from 1990 to 2001 with an r-squared of 0.94,
# then flatly stopped: 0.03 log points a year over 2002 to 2009, with an
# r-squared of 0.00. The line fitted to the whole baseline, which looked so
# convincing at 0.96, is a straight line drawn through a steep segment and a
# flat one.
#
# **That matters for the drift-adjusted estimate, and not in its favour.**
# Extrapolating 2.13 log points a year forward from the baseline midpoint
# assumes a convergence that the baseline itself shows had already ended. The
# minus 21% is the worst of the three estimates rather than merely the third,
# and it is reported here only because an analyst who spotted the pre-trend and
# corrected for it mechanically would produce it.
#
# **What happens at 2010 is a step, not a trend.** The gap drops 11.6 log points
# in a single year, rebounds 5.5 the next, and then moves 0.10 log points a year
# on average for fourteen years. A biennial conservation acquisition programme
# compounds: targets are set every two years and the savings accumulate, so the
# signature is a widening gap, not a one-year jump followed by fifteen flat
# years. 2010 is also the trough of the recession's effect on household
# consumption, which produces exactly this shape and applies to Washington more
# than to the Plains and Southern states left in the donor pool.
#
# The 2010 step is the one thing in this notebook that could be the policy. It
# is a single observation, it does not compound, and it is indistinguishable
# from a recession year. That is not a finding.

# %%
fig, ax = plt.subplots(figsize=(9.5, 5.0), constrained_layout=True)

ax.axhline(0, color=PALETTE["reference_line"], lw=1)
ax.axvspan(
    EIA937_ANTICIPATION_YEARS[0] - 0.5,
    EIA937_ANTICIPATION_YEARS[-1] + 0.5,
    color=PALETTE["emphasis"],
    alpha=0.12,
)
ax.plot(
    coefficients.index,
    coefficients,
    color=PALETTE["treated"],
    lw=2.2,
    marker="o",
    markersize=3.5,
    label="Washington against the donor average",
)
fitted = slope * np.asarray(event_window, dtype=float) + (
    coefficients.loc[pre].mean() - slope * np.mean(pre)
)
ax.plot(
    event_window,
    fitted,
    color=PALETTE["neutral"],
    lw=1.4,
    ls="--",
    label=f"baseline trend extrapolated, {slope * 100:.2f} log points/year",
)
ax.axvline(EIA937_TREATMENT_YEAR, color=PALETTE["reference_line"], lw=1, ls=":")
ax.annotate(
    "convergence stops here, in 2002,\neight years before the policy",
    xy=(2002, float(coefficients.loc[2002])),
    xytext=(2003.5, 0.20),
    textcoords="data",
    fontsize=9,
    color=PALETTE["treated"],
    arrowprops={"arrowstyle": "->", "color": PALETTE["treated"], "lw": 1},
)
ax.annotate(
    "one-year step, then flat\nfor fourteen years",
    xy=(2010, float(coefficients.loc[2010])),
    xytext=(2013.5, -0.49),
    textcoords="data",
    fontsize=9,
    color=PALETTE["neutral"],
    arrowprops={"arrowstyle": "->", "color": PALETTE["neutral"], "lw": 1},
)
ax.set_ylim(-0.55, 0.42)
ax.set_xlabel("year")
ax.set_ylabel("log gap to the donor average\n(2006 = 0)")
ax.set_title("The convergence ends in 2002, and the extrapolated trend was never going to hold")
ax.legend(loc="upper right", fontsize=9)
fig.savefig(PATHS.figures / "second_case_event_study.png", dpi=200)
plt.show()

# %% [markdown]
# ## The estimate rests on one state
#
# Notebook `03` found the synthetic control's weights barely identified with 39
# donors and 30 baseline years. With 22 donors it is worse.

# %%
synthetic.weights[synthetic.weights > 0.001].to_frame().round(3)

# %%
base_fit = synthetic.pre_rmspe / residential.loc[pre, "WA"].mean() * 100
print(f"full pool: avoided {synthetic.avoided_percent:.2f}%, baseline fit {base_fit:.2f}%")

loo = []
for state in synthetic.weights[synthetic.weights > 0.001].index:
    dropped = fit_synthetic_control(residential, "WA", [d for d in donors if d != state], pre, post)
    loo.append(
        {
            "donor dropped": state,
            "weight": synthetic.weights[state],
            "avoided % without it": dropped.avoided_percent,
            "shift, pp": dropped.avoided_percent - synthetic.avoided_percent,
            "baseline fit %": dropped.pre_rmspe / residential.loc[pre, "WA"].mean() * 100,
        }
    )
pd.DataFrame(loo).set_index("donor dropped").round(2)

# %% [markdown]
# **Idaho carries 90% of the counterfactual.** This is a two-state comparison
# wearing a synthetic control's clothes. Removing Idaho takes the estimate from
# 3.4% to 13.4% and more than doubles the baseline error, from 2.9% of level to
# 7.5%, so the specification is not defensible without it, but nor is a headline
# that rests entirely on one neighbour.
#
# Idaho is a defensible choice on the merits, which is the one piece of luck in
# this design: it is among the three permitted donors with a meaningful
# hydroelectric share, though at about half of Washington's. The optimiser found the
# one good neighbour the policy exclusion left behind.
#
# What that costs is visible in the single-comparator distribution from
# notebook `04`, computed here across all 22 permitted donors.

# %%
pairwise = pairwise_did(residential, "WA", donors, pre, post)["avoided_percent"]
pd.Series(
    {
        "lowest": pairwise.min(),
        "lowest against": pairwise.idxmin(),
        "median": pairwise.median(),
        "highest": pairwise.max(),
        "highest against": pairwise.idxmax(),
        "range, points": pairwise.max() - pairwise.min(),
        "donors reporting a saving": int((pairwise > 0).sum()),
        "donors reporting an increase": int((pairwise < 0).sum()),
    },
    name="one comparator at a time",
).to_frame()

# %% [markdown]
# Two facts pull in opposite directions and both are worth having.
#
# **All 22 comparators report a saving,** from 3.6% to 27.4%. Not one says
# Washington's residential consumption rose relative to a donor. On its own
# that looks like strong evidence.
#
# **And the synthetic control landed on the single most conservative of them.**
# Idaho gives 3.6%, the lowest of 22, against a median of 19.6%. That is not
# cherry-picking, because the optimiser chose Idaho for baseline fit and never
# saw the reporting period. It is notebook `06`'s correlation of 0.78 between
# baseline fit and reported effect, showing up in the starkest possible form:
# the best-matched comparator gives the smallest answer, and the other 21 are
# measuring convergence.

# %% [markdown]
# ## Inference, on the statistic registered in advance
#
# ADR-0006 nominated the **signed RMSPE ratio**, one-sided in the direction the
# policy intends, with no credibility filter on the primary result and all four
# statistics reported. That was written before this data was opened,
# specifically so that what follows could not be shopped.


# %%
def inference_table(wide: pd.DataFrame, label: str) -> pd.DataFrame:
    """Every statistic ADR-0006 requires, with the primary flagged."""
    placebos = placebo_in_space(wide, "WA", donors, pre, post)
    levels = wide.loc[pre].mean()
    placebos["pre_fit_pct"] = placebos["pre_rmspe"] / levels[placebos.index] * 100
    placebos["signed_ratio"] = np.where(
        placebos["avoided_percent"] > 0, placebos["rmspe_ratio"], -placebos["rmspe_ratio"]
    )
    placebos["fit_adjusted"] = placebos["avoided_percent"] / placebos["pre_fit_pct"]

    rows = []
    for name, column, primary in (
        ("signed RMSPE ratio", "signed_ratio", True),
        ("RMSPE ratio, unsigned", "rmspe_ratio", False),
        ("avoided energy use, %", "avoided_percent", False),
        ("avoided % over baseline-fit %", "fit_adjusted", False),
    ):
        result = permutation_p_value(placebos, column)
        rows.append(
            {
                "outcome": label,
                "statistic": name,
                "primary": primary,
                "WA value": result.statistic,
                "rank": f"{result.rank} of {result.n_units}",
                "p": result.p_value,
                "floor": result.smallest_attainable,
            }
        )
    return pd.DataFrame(rows), placebos


residential_tests, residential_placebos = inference_table(residential, "residential")
commercial_tests, commercial_placebos = inference_table(commercial, "commercial")
pd.concat([residential_tests, commercial_tests]).set_index(["outcome", "statistic"]).round(3)

# %% [markdown]
# **The registered test does not reject, on either outcome.** Residential ranks
# 7th of 23 with p = 0.304; commercial ranks 9th of 23 with p = 0.391.
#
# Unlike notebook `05`, the statistics do not disagree in any way that matters.
# Every one of the eight cells is far from the 0.043 floor, and the closest any
# comes to conventional significance is 0.217. Registering the statistic in
# advance turned out not to change the answer here, which is exactly the
# circumstance in which pre-registration is invisible and still worth having:
# nobody can now claim it would have.

# %%
ladder = []
for label, placebos in (("residential", residential_placebos), ("commercial", commercial_placebos)):
    for multiple in CREDIBILITY_MULTIPLES:
        kept = filter_on_pre_fit(placebos, multiple)
        result = permutation_p_value(kept, "signed_ratio")
        ladder.append(
            {
                "outcome": label,
                "pre-fit multiple": multiple,
                "units kept": result.n_units,
                "rank": result.rank,
                "p": result.p_value,
            }
        )
pd.DataFrame(ladder).set_index(["outcome", "pre-fit multiple"]).round(3)

# %% [markdown]
# The credibility ladder is reported as sensitivity, not as a result, because
# ADR-0006 registered the unfiltered version as primary. It moves nothing:
# every rung leaves the rank essentially unchanged.

# %% [markdown]
# ## Placebo tests for every variant
#
# The three estimates that straddle zero, the two leave-one-out fits and the
# 22 single comparators were reported above without inference. Each gets a
# placebo test here, decided before the results were seen. Where a variant
# has a counterfactual path, the statistic is the one ADR-0006 registered for
# this notebook, the signed RMSPE ratio. The two-way fixed effects coefficient
# and its drift-adjusted version have no path, so their test ranks avoided
# energy use, the only test available for them, and is labelled as such.

# %%
variant_rows = [
    variant_row(
        "two-way fixed effects",
        two_way_placebo(residential, "WA", donors, pre, post),
        registered="avoided_percent",
    ),
    variant_row(
        "two-way fixed effects, drift adjusted",
        drift_adjusted_placebo(
            residential, "WA", donors, pre, post, event_window, EIA937_BASELINE_END
        ),
        registered="avoided_percent",
    ),
]
for row in loo:
    dropped = row["donor dropped"]
    pool = [d for d in donors if d != dropped]
    variant_rows.append(
        variant_row(
            f"synthetic control without {dropped}",
            add_signed_ratio(placebo_in_space(residential, "WA", pool, pre, post)),
            registered="signed_ratio",
        )
    )
second_case_variants = pd.DataFrame(variant_rows).set_index("variant")
comparator_tests = single_comparator_placebos(
    residential, "WA", donors, pre, post, two_way_fixed_effects_estimator, signed=True
)
print(
    "single comparators rejecting at 10% on the signed ratio: "
    f"{int((comparator_tests['registered p'] <= 0.10).sum())} of {len(comparator_tests)}"
)
print(
    "single comparators rejecting at 10% on avoided energy use: "
    f"{int((comparator_tests['p on avoided %'] <= 0.10).sum())} of {len(comparator_tests)}",
    end="\n\n",
)
second_case_variants.round(3)

# %% [markdown]
# **One variant ranks first, and it is the one the event study already
# explained.** Two-way fixed effects reports 19.2% and no placebo state beats
# it, so it sits at the floor, p = 0.043. That is not a detection. The gap that
# estimator measures is Washington's convergence toward the donor pool, which
# the sub-window fits above show had stopped by 2002, eight years before the
# policy. A placebo test ranks how unusual a number is among states, not what
# caused it, and a pre-trend that only Washington has is exactly what makes a
# number unusual. ADR-0007's conclusion rests on the registered synthetic
# control and the noise floor, and neither changes.
#
# The rest agree with the null. The drift-adjusted estimate ranks 22nd of 23.
# Dropping Idaho or Tennessee leaves the synthetic control short of rejection
# (p = 0.227 and 0.409 on the signed ratio). Against single comparators,
# Washington's fall ranks first on avoided energy use against all 22, as it
# would if the convergence were the whole story, yet only 4 of the 22 reject on
# the signed ratio, which accounts for baseline fit.

# %% [markdown]
# ## The finding that settles it: the estimate is below the noise floor
#
# A p-value of 0.304 says the data cannot distinguish this from chance. It does
# not say how large an effect the design could have found. Backdating answers
# that, by moving the intervention into periods where nothing happened and
# seeing what the method invents.

# %%
floors = []
for label, wide in (("residential", residential), ("commercial", commercial)):
    fitted = fit_synthetic_control(wide, "WA", donors, pre, post)
    for fake_year in (1996, 1999, 2002):
        placebo_fit = backdate(
            wide,
            "WA",
            donors,
            fake_year,
            real_baseline_start=EIA937_BASELINE_START,
            real_treatment_year=EIA937_TREATMENT_YEAR,
            anticipation_years=EIA937_ANTICIPATION_YEARS,
            reporting_length=len(post),
        )
        floors.append(
            {
                "outcome": label,
                "pretend treatment year": fake_year,
                "reporting window": f"{min(placebo_fit.post_years)}-{max(placebo_fit.post_years)}",
                "manufactured effect %": placebo_fit.avoided_percent,
                "real estimate %": fitted.avoided_percent,
            }
        )
floor_table = pd.DataFrame(floors).set_index(["outcome", "pretend treatment year"])
floor_table.round(2)

# %% [markdown]
# **Five of the six backdated placebos return a larger effect than the real
# one.** On the residential outcome the method manufactures 4.8% to 5.4% in
# windows where no policy existed, against a measured 3.4%, so all three exceed
# it. On commercial it manufactures 14.3% and 12.0% against a measured 5.0%.
#
# The exception is worth naming rather than glossing. Backdating commercial to
# 2002 returns 0.3%, well below the measured effect, and it is the one placebo
# whose fake reporting window is only five years rather than the eight or eleven
# the others get. A short window gives the method less room to drift, which is a
# property of the check rather than a reprieve for the estimate.
#
# This is what a null looks like when it is worth something. The first case had
# the same check and passed it: backdating produced at most 13% against a
# measured 38%, roughly three times the noise. Here the measured effect is
# *smaller* than the noise the design generates on quiet periods.
#
# So the conclusion is not that the effect is small and we cannot tell. It is
# that this design, on this data, could not have detected an effect of the size
# Initiative 937 plausibly produced. Reporting a 3.4% saving as a finding would
# be reporting the design's own noise.

# %%
fig, ax = plt.subplots(figsize=(9.5, 4.4), constrained_layout=True)

labels, values = [], []
for label in ("residential", "commercial"):
    subset = floor_table.loc[label]
    ceiling = subset["manufactured effect %"].max()
    ax.barh(
        len(labels),
        ceiling,
        color=PALETTE["donor"],
        height=0.62,
        label="largest effect backdating invents" if not labels else None,
    )
    ax.barh(
        len(labels),
        subset["real estimate %"].iloc[0],
        color=PALETTE["treated"],
        height=0.30,
        label="measured estimate" if not labels else None,
    )
    labels.append(label)
    values.append((ceiling, subset["real estimate %"].iloc[0]))

for position, (ceiling, measured) in enumerate(values):
    ax.annotate(
        f"noise {ceiling:.1f}%",
        xy=(ceiling, position),
        xytext=(5, 7),
        textcoords="offset points",
        fontsize=9,
        color=PALETTE["neutral"],
    )
    ax.annotate(
        f"measured {measured:.1f}%",
        xy=(measured, position),
        xytext=(5, -12),
        textcoords="offset points",
        fontsize=9,
        color=PALETTE["treated"],
    )
ax.set_yticks(range(len(labels)))
ax.set_yticklabels([f"{label}\nper capita" for label in labels])
ax.set_xlim(0, 18)
ax.set_xlabel("avoided energy use (%)")
ax.set_title("The measured effect is smaller than what this design invents on quiet periods")
ax.legend(loc="lower right", fontsize=9)
fig.savefig(PATHS.figures / "second_case_noise_floor.png", dpi=200)
plt.show()

# %% [markdown]
# ## The portable checklist
#
# This section is written to be read on its own, without the rest of the repo.
#
# It comes from two state-level counterfactual baseline studies of Washington,
# each with a single treated unit and a synthetic control built from other
# states. The **first case** estimates the industrial electricity avoided after
# the 2001 aluminum smelter curtailment: a large, unmistakable effect. The
# **second case** estimates the effect of Initiative 937, a conservation mandate
# binding from 2010, on residential and commercial electricity per head: a
# small effect that may be zero, and the study returned a null. The same
# checks apply to any one-treated-unit comparison-group design, whether the
# unit is a state, a utility territory or a single large site.
#
# The items are in the order they have to be done. Each earned its place by
# going wrong, or nearly wrong, in one of the two cases.
#
# **Before any data is opened**
#
# 1. **Date the intervention from the statute, not the headline.** The first
#    case was remembered as 1999 and the data says 2001: starting there would
#    have counted untreated years as treated. The second looked like 2012, the
#    first renewable milestone, and the conservation targets actually bound
#    from 2010: starting there would have put two treated years in the
#    baseline.
# 2. **Withhold an anticipation window and say how long.** The first case
#    withheld one year, the second three. In the first case Washington was
#    already 12% down in the year before the treatment year, and ranked first
#    of forty against placebo units in that year.
# 3. **Register the donor pool on a mechanism**, not on which pool gives the
#    nicer answer, and accept that policy cleanliness and similarity trade off.
#    In the second case, excluding every state with a similar policy left a
#    pool that was clean on policy and poorly matched on everything else.
# 4. **Register the test statistic.** In the first case, four defensible
#    statistics moved the p-value from 0.025 to 0.275, an order of magnitude,
#    and it was the one design choice nobody had fixed in advance.
# 5. **Register the outcome, and carry a second one.** In the first case
#    industrial electricity and total industrial energy disagree by a factor of
#    two. The rule excluding states hit by the same shock moved the estimate
#    by under 2 points on electricity and by nearly 6 on total energy, with the
#    donor weights fitted the same way on both.
#
# **While estimating**
#
# 6. **Plot the treated unit against the donor pool before modelling.** In the
#    second case Washington converges on its donors and crosses below them, and
#    that crossover, visible by eye, decides which estimator says what.
# 7. **Test parallel trends on the baseline and report the slope.** Both cases
#    fail it. Then fit the slope on sub-windows: in the second case one line
#    through the whole baseline had an r-squared of 0.96, and the drift it
#    measured had stopped eight years before the policy.
# 8. **Report baseline fit next to every estimate.** Across eight estimators
#    (seven distinct) in the first case, the correlation between baseline fit
#    and reported effect was 0.78, so an estimate without its fit cannot be
#    interpreted.
# 9. **Look at the weights.** If one donor carries 90% of the counterfactual,
#    as one did in the second case, the study is a comparison with that one
#    state and should be described as one.
# 10. **Vary the design, not just the estimator.** In the first case the design
#     explained more of the variation in the estimate than the estimator did,
#     and their interaction explained more than either.
#
# **Before reporting**
#
# 11. **Backdate into a quiet period and measure what the method invents.**
#     This is the check that separated the two cases. The first case's estimate
#     was roughly three times the largest effect backdating invented; the
#     second case's was smaller than it.
# 12. **Use permutation, never a standard error.** One treated unit means there
#     is nothing to cluster on.
# 13. **Report the smallest attainable p-value beside the p-value.** With one
#     treated unit and N donors it is 1/(N + 1): 0.043 with 22 donors, 0.025
#     with 39. A reader should not have to work that out.
# 14. **Find one number that needs no counterfactual.** In the first case a
#     bottom-up engineering estimate of the smelters' load was the firmest
#     evidence, and the only check that rejected two estimators outright.
# 15. **Publish the null.** Say in writing before the data is opened that a
#     null will be published. The second case was committed to that way, and it
#     came back a null.

# %% [markdown]
# The headline numbers, written to `reports/results_second_case.json` so the
# README and the published site read them rather than retyping them.

# %%
primary = residential_tests[residential_tests["primary"]].iloc[0]
written = write_results(
    "second_case",
    {
        "residential_avoided_percent": synthetic.avoided_percent,
        "registered_p": primary["p"],
        "p_floor": primary["floor"],
        "backdating_max_percent": floor_table.loc["residential", "manufactured effect %"].max(),
        "donors": len(donors),
    },
)
print(f"wrote {written.relative_to(PATHS.root).as_posix()}")

# %% [markdown]
# ---
# ## Closing
#
# **Finding: no detectable effect of Initiative 937 on Washington's residential
# or commercial electricity use per head, and the design could not have found
# one of the size the policy plausibly produced.**
#
# The synthetic control estimates a 3.4% reduction in residential electricity
# per capita and 5.0% in commercial. The pre-registered test does not reject on
# either, at p = 0.304 and p = 0.391 against a floor of 0.043, and the other
# three statistics agree. Backdating the intervention into the 1990s
# manufactures larger effects than the real one, so the point estimate sits
# below the design's own noise floor.
#
# **The three-way disagreement is the methodological result.** Two-way fixed
# effects says 19% saved, the synthetic control says 3%, and extrapolating the
# baseline trend says 21% *added*. Forty points, straddling zero, from the same
# data. What separates them is how each handles Washington's convergence toward
# its donor pool.
#
# **And the convergence had already stopped inside the baseline.** It ran at
# 2.09 log points a year from 1990 to 2001, then 0.03 a year from 2002 to 2009.
# The straight line through the whole baseline has an r-squared of 0.96 and is
# an artefact of drawing one line through two regimes. So the drift-adjusted
# minus 21% extrapolates a trend the data had already abandoned, which makes it
# the worst of the three rather than a third opinion. It is reported because a
# careful analyst who corrected for the pre-trend mechanically would get it.
#
# The one feature that could be the policy is a single 11.6 log point step
# between 2009 and 2010, which rebounds 5.5 the following year and then moves
# 0.10 a year for fourteen years. Biennial conservation targets compound, so
# they should widen a gap rather than jog it once. 2010 was also a recession
# year for household consumption. A single non-compounding step is not a
# finding.
#
# **The estimate rests on Idaho**, which carries 90% of the counterfactual.
# That is defensible, since Idaho is among the few permitted donors with a
# meaningful hydroelectric share, and it is also the single most
# conservative of the 22 possible comparators, giving 3.6% against a median of
# 19.6%. The other 21 are measuring convergence.
#
# **What this does not say.** It does not say Washington's utilities acquired
# no conservation. The donor exclusion is statutory, and utilities in states
# without a mandate run conservation programmes too, so the estimand is savings
# *in excess of* what an unmandated utility would have done. A null on that
# quantity is a net-to-gross statement, not a gross one.
#
# **What it says about the method.** Applied to a 45% collapse the machinery
# returned 38% with an engineering cross-check at 71% to 93% of a physical
# ceiling. Applied to a policy expected to move a few percent, it returned a
# number smaller than its own noise and said so. Both are the right answer. A
# method that only ever finds effects would have found one here.
