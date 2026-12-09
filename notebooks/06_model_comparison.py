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
# # 06 Does the answer depend on the estimator or on the design?
#
# **Question this notebook answers:** across eight estimators and six designs,
# how much of the disagreement is the method and how much is the decisions made
# before any method was run?
#
# **Consumes:** the raw SEDS extract, so that every design variant can be built
# from the same source rather than from a panel that has already had one design
# baked into it.
#
# **Produces:** the comparison table, a forty-eight cell estimator by design
# grid with its variance decomposition, the relationship between baseline fit
# and reported effect, and a ranking of every design lever measured anywhere in
# this project. Charts in `reports/figures/`.
#
# **Runtime:** About 25 minutes on a laptop, almost all of it the placebo refits of
# synthetic difference in differences across the design grid.
#
# ---
#
# This is the notebook the project was built for. Everything before it argued
# about one estimator at a time. Notebook `02` showed the industry-default
# baseline failing, `03` built a weighted comparison group and found the
# weights barely identified, `04` showed the panel estimator was an average of
# 39 naive comparisons resting on a pre-trend that fails its own test, and `05`
# found the pre-registered significance test did not reject.
#
# The obvious question a reader has by now is whether any of that is a fact
# about the world or a fact about the tools. So: same event, same data, eight
# estimators, one table. Then the same eight under six different designs, to
# see which of the two sources of disagreement is larger.
#
# The project set out with a prediction: that the donor pool decision would
# dominate the estimator choice. That prediction is tested here and, by the
# typical shift, it does not survive.

# %%
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from mvbaseline.config import (
    CONTAMINATED_DONORS,
    OUTCOME_MSN,
    PATHS,
    REPORTING_END,
    REPORTING_START,
    SECONDARY_OUTCOME_MSN,
    TREATMENT_YEAR,
)
from mvbaseline.engineering import engineering_nra
from mvbaseline.estimators import (
    augmented_synthetic_control,
    interrupted_time_series,
    matrix_completion,
    structural_time_series,
    synthetic_difference_in_differences,
    trend_baseline_estimator,
    two_way_fixed_effects_estimator,
)
from mvbaseline.inference import permutation_p_value, placebo_for_estimator, variant_row
from mvbaseline.levers import paired_shifts, shifts_from, summarise_shifts
from mvbaseline.panel import baseline_years
from mvbaseline.plotting import PALETTE, set_style
from mvbaseline.results import read_results, write_results
from mvbaseline.seds import load_seds, select_series
from mvbaseline.synth import fit_synthetic_control

PATHS.ensure()
set_style()

seds = load_seds()


def wide_frame(msn: str) -> pd.DataFrame:
    """Every state SEDS reports, so each design variant is built from source."""
    matrix = select_series(seds, msn).pivot_table(index="year", columns="state", values="value")
    return matrix.drop(columns=[c for c in ("US", "DC") if c in matrix.columns])


def synthetic_control_estimator(outcome, treated, donors, pre_years, post_years):
    """`mvbaseline.synth` in the shared interface, so it can be scored alongside."""
    from mvbaseline.estimators import EstimatorResult

    fitted = fit_synthetic_control(outcome, treated, donors, pre_years, post_years)
    return EstimatorResult(
        name="synthetic control",
        treated=fitted.treated,
        counterfactual=fitted.synthetic,
        pre_years=tuple(pre_years),
        post_years=tuple(post_years),
        weights=fitted.weights,
    )


ESTIMATORS = {
    "ASHRAE G14 baseline": trend_baseline_estimator,
    "interrupted time series": interrupted_time_series,
    "two-way fixed effects": two_way_fixed_effects_estimator,
    "synthetic control": synthetic_control_estimator,
    "augmented synth control": augmented_synthetic_control,
    "synthetic diff in diff": synthetic_difference_in_differences,
    "matrix completion": matrix_completion,
    "structural time series": structural_time_series,
}

levels = wide_frame(OUTCOME_MSN)
secondary = wide_frame(SECONDARY_OUTCOME_MSN)
pre = list(baseline_years())
post = [y for y in range(REPORTING_START, REPORTING_END + 1) if y in levels.index]
every_state = [s for s in levels.columns if s != "WA"]
registered = [s for s in every_state if s not in CONTAMINATED_DONORS]

print(f"{len(ESTIMATORS)} estimators, {len(registered)} registered donors")
print(f"baseline {pre[0]} to {pre[-1]}, reporting {post[0]} to {post[-1]}")

# %% [markdown]
# ## What each estimator is actually assuming
#
# The methods differ less in their machinery than in what they are willing to
# assume, and the machinery is what usually gets discussed. Laid out by
# assumption instead:
#
# | Estimator | The counterfactual is | It needs you to believe |
# |---|---|---|
# | ASHRAE G14 baseline | the treated unit's own fitted trend | nothing else would have changed the trend |
# | Interrupted time series | the same trend, from a segmented fit | the same thing |
# | Two-way fixed effects | the equal-weighted donor average | parallel trends, every donor equally informative |
# | Synthetic control | a convex weighted donor average | a weighted average can reproduce the baseline |
# | Augmented synthetic control | that, plus a ridge correction | the leftover imbalance projects forward linearly |
# | Synthetic difference in differences | donors weighted, years weighted | parallel trends after weighting both |
# | Matrix completion | a low-rank factor model | the panel is driven by a few latent factors |
# | Structural time series | a random-walk level plus a donor regressor | the level absorbs drift the donors miss |
#
# Two things are worth noticing before any numbers appear. The first two rows
# need no comparison group at all, which is both their appeal in a real M&V
# engagement and the failure notebook `02` was built around. And only matrix
# completion assumes something about the panel's structure rather than about
# the treated unit's similarity to donors, which makes it the one method here
# whose failure mode is genuinely different from the others.


# %%
def run_all(outcome, donors, post_years, estimators=None):
    """Every estimator on one design, returning the fitted results by name."""
    estimators = ESTIMATORS if estimators is None else estimators
    return {name: fn(outcome, "WA", donors, pre, post_years) for name, fn in estimators.items()}


fitted = run_all(levels, registered, post)
deemed = engineering_nra()

comparison = pd.DataFrame(
    [
        {
            "estimator": name,
            "avoided %": result.avoided_percent,
            "annual gap, bBtu": -result.att,
            "baseline fit, % of level": result.pre_rmspe_percent,
            "model interval, not inference": (
                f"{result.interval[0]:.0f} to {result.interval[1]:.0f}"
                if result.interval
                else "none"
            ),
            "above engineering ceiling": -result.att > deemed.high_billion_btu,
        }
        for name, result in fitted.items()
    ]
).set_index("estimator")
comparison.round(2).sort_values("avoided %")

# %% [markdown]
# The structural time series is the only method that returns an interval of
# its own, from its state-space model. It is shown as the model reports it,
# and it is not inference: with one treated unit, the placebo tests in
# notebook `05` are the only valid route to uncertainty.

# %% [markdown]
# ## Finding one: two of the eight are the same estimator
#
# The trend baseline and the interrupted time series agree to six decimal
# places, and that is not a coincidence worth remarking on. It is an algebraic
# identity.
#
# A segmented regression with both a level shift and a slope shift lets the
# reporting period have its own line entirely, so the pre-period coefficients
# are determined by pre-period data alone, which is exactly what fitting a
# trend to the baseline does. The two counterfactuals are the same line.
#
# It matters because a comparison table showing eight methods, two of which
# agree exactly, invites a reader to treat that agreement as corroboration.
# `tests/test_estimators.py` now asserts the identity so it cannot be presented
# as anything else. **There are seven distinct estimators here, not eight.**

# %%
pd.Series(
    {
        "G14 baseline avoided %": fitted["ASHRAE G14 baseline"].avoided_percent,
        "interrupted time series avoided %": fitted["interrupted time series"].avoided_percent,
        "largest difference in the counterfactual path": float(
            (
                fitted["ASHRAE G14 baseline"].counterfactual
                - fitted["interrupted time series"].counterfactual
            )
            .abs()
            .max()
        ),
    },
    name="the same estimator twice",
).round(8).to_frame()

# %% [markdown]
# ## Finding two: the spread is one axis, not seven opinions
#
# The seven distinct methods span about fifteen percentage points. That could
# be seven independent judgements about a hard problem, in which case averaging
# them would be reasonable and the spread would be a fair uncertainty band.
#
# It is not. The estimates line up almost perfectly along a single variable,
# and that variable is how hard the method works to reproduce Washington's
# baseline.

# %%
fit_versus_effect = comparison[["baseline fit, % of level", "avoided %"]].sort_values(
    "baseline fit, % of level"
)
correlation = fit_versus_effect["baseline fit, % of level"].corr(fit_versus_effect["avoided %"])
print(f"correlation between baseline fit and reported effect: {correlation:.2f}")
fit_versus_effect.round(2)

# %%
fig, ax = plt.subplots(figsize=(9, 5.2), constrained_layout=True)

uses_donors = {
    name: name not in ("ASHRAE G14 baseline", "interrupted time series")
    for name in comparison.index
}
# The trend baseline and the interrupted time series are the same estimator, so
# they land on exactly the same point. Labelling them separately prints one
# caption over the other, so they are merged into a single label.
merged: dict[tuple[float, float], list[str]] = {}
for name, row in comparison.iterrows():
    key = (round(row["baseline fit, % of level"], 4), round(row["avoided %"], 4))
    merged.setdefault(key, []).append(name)

for (fit, effect), names in merged.items():
    colour = PALETTE["synthetic"] if uses_donors[names[0]] else PALETTE["treated"]
    ax.scatter(fit, effect, s=130, color=colour, zorder=3)
    ax.annotate(
        names[0] if len(names) == 1 else " = ".join(names),
        xy=(fit, effect),
        xytext=(8, -3),
        textcoords="offset points",
        fontsize=9,
        color=PALETTE["neutral"],
    )

x = comparison["baseline fit, % of level"].to_numpy(float)
y = comparison["avoided %"].to_numpy(float)
slope, intercept = np.polyfit(x, y, 1)
grid_x = np.linspace(x.min() - 0.5, x.max() + 0.5, 20)
ax.plot(grid_x, slope * grid_x + intercept, color=PALETTE["neutral"], lw=1.2, ls="--")

handles = [
    plt.Line2D([], [], marker="o", ls="", color=PALETTE["synthetic"], label="uses a donor pool"),
    plt.Line2D([], [], marker="o", ls="", color=PALETTE["treated"], label="treated unit only"),
]
ax.legend(handles=handles, loc="upper left", fontsize=9)
ax.set_xlim(5.0, 15.5)
ax.set_xlabel("baseline fit (pre-treatment RMSPE, % of Washington's level)")
ax.set_ylabel("avoided energy use (%)")
ax.set_title(
    f"Methods that reproduce the baseline better report smaller effects (r = {correlation:.2f})"
)
fig.savefig(PATHS.figures / "compare_fit_versus_effect.png", dpi=200)
plt.show()

# %% [markdown]
# The correlation is 0.78 across seven distinct methods, and the ordering is
# not subtle. The two methods with no comparison group at all sit at the top
# with the worst baseline fit. Two-way fixed effects, which has a comparison
# group but weights every donor equally, fits worst of all and sits with them.
# The methods that choose donor weights to reproduce the baseline sit at the
# bottom.
#
# This is notebook `04`'s finding arriving from a different direction. There,
# among 39 single comparators, the correlation between poor baseline fit and a
# larger estimate was 0.43, and the drift correction moved the panel estimate
# from 49.1% to 38.1%. Here the same mechanism separates the estimators into
# two families.

# %%
matches_baseline = [
    "synthetic control",
    "augmented synth control",
    "matrix completion",
]
does_not = ["ASHRAE G14 baseline", "interrupted time series", "two-way fixed effects"]
families = pd.Series(
    {
        "mean, methods that fit donor weights to the baseline": comparison.loc[
            matches_baseline, "avoided %"
        ].mean(),
        "mean, methods that do not": comparison.loc[does_not, "avoided %"].mean(),
        "total spread across all estimators": comparison["avoided %"].max()
        - comparison["avoided %"].min(),
    },
    name="avoided energy use, %",
)
families["gap between the two families"] = (
    families["mean, methods that do not"]
    - families["mean, methods that fit donor weights to the baseline"]
)
families.round(1).to_frame()

# %% [markdown]
# **The gap between the two families is 12.5 points of the 15.2 total.** So the
# estimator spread is not seven opinions to be averaged. It is one design
# decision, whether the counterfactual is forced onto the treated unit's
# baseline, showing up as an apparent methodological disagreement. The two
# estimators that sit between the families, synthetic difference in differences
# and the structural time series, are exactly the two that do this partly:
# one matches shape up to a constant, the other lets a random-walk level absorb
# some of the drift.
#
# Averaging across these methods would average across a known bias rather than
# across independent judgements.

# %%
fig, ax = plt.subplots(figsize=(9.5, 5.4), constrained_layout=True)

ax.axvspan(pre[0], pre[-1], color=PALETTE["baseline"], zorder=0)
ax.axvspan(post[0], post[-1], color=PALETTE["reporting"], zorder=0)
ax.axvline(TREATMENT_YEAR, color=PALETTE["reference_line"], lw=1, ls=":", zorder=1)

palette = plt.cm.viridis(np.linspace(0.05, 0.9, len(fitted)))
ordered = comparison.sort_values("avoided %", ascending=False).index
for colour, name in zip(palette, ordered, strict=True):
    result = fitted[name]
    ax.plot(
        result.counterfactual.index,
        result.counterfactual / 1000,
        lw=1.5,
        color=colour,
        label=f"{name} ({result.avoided_percent:.0f}%)",
    )
observed = fitted["synthetic control"].treated
ax.plot(
    observed.index, observed / 1000, color=PALETTE["treated"], lw=2.8, label="Washington, observed"
)

ax.set_xlim(pre[0], post[-1])
ax.set_xlabel("year")
ax.set_ylabel("industrial electricity\n(trillion Btu)")
ax.set_title("No counterfactual tracks the baseline exactly, and after 2001 they span 15 points")
ax.legend(loc="lower left", fontsize=8, ncol=2)
fig.savefig(PATHS.figures / "compare_counterfactual_paths.png", dpi=200)
plt.show()

# %% [markdown]
# ## The grid: eight estimators, six designs
#
# A design here is a decision made before any estimator runs. Each varies one
# thing against the registered specification and nothing else.

# %%
designs = {
    "registered": (levels, registered, post),
    "unrestricted pool": (levels, every_state, post),
    "drop top donor (PA)": (levels, [d for d in registered if d != "PA"], post),
    "reporting to 2005": (levels, registered, [y for y in post if y <= 2005]),
    "reporting to 2015": (
        levels,
        registered,
        [y for y in range(REPORTING_START, 2016) if y in levels.index],
    ),
    "secondary outcome": (secondary, registered, post),
}

cells = []
for design, (matrix, pool, window) in designs.items():
    for name, result in run_all(matrix, pool, window).items():
        cells.append(
            {
                "design": design,
                "estimator": name,
                "avoided": result.avoided_percent,
                "pre_fit": result.pre_rmspe_percent,
            }
        )
grid = pd.DataFrame(cells)
table = grid.pivot_table(index="estimator", columns="design", values="avoided")[list(designs)]
table.round(1)

# %%
fig, ax = plt.subplots(figsize=(9.5, 4.8), constrained_layout=True)

ordered_rows = table.mean(axis=1).sort_values(ascending=False).index
display = table.loc[ordered_rows]
image = ax.imshow(display.to_numpy(float), cmap="RdYlBu_r", aspect="auto", vmin=15, vmax=70)
ax.set_xticks(range(len(display.columns)))
ax.set_xticklabels(display.columns, rotation=30, ha="right", fontsize=9)
ax.set_yticks(range(len(display.index)))
ax.set_yticklabels(display.index, fontsize=9)
for row in range(display.shape[0]):
    for column in range(display.shape[1]):
        value = display.to_numpy(float)[row, column]
        ax.text(
            column,
            row,
            f"{value:.0f}",
            ha="center",
            va="center",
            fontsize=9,
            color="white" if value > 55 or value < 25 else "black",
        )
fig.colorbar(image, ax=ax, label="avoided energy use (%)")
ax.set_title("No cell of this grid is wrong, and they span 50 points")
fig.savefig(PATHS.figures / "compare_grid.png", dpi=200)
plt.show()

# %% [markdown]
# ## Does each estimate survive a placebo test?
#
# The table above gives seven point estimates and no inference, and with one
# treated unit no estimator here has a valid standard error. So each one goes
# through the permutation test notebook `05` applied to the synthetic control:
# refit it with each of the 39 donors standing in as the treated state,
# Washington left out of every placebo's donor pool, and rank Washington among
# the 40.
#
# The statistic is fixed here, before the result is seen, and it is the one
# registered for notebooks `00` to `06`: the unsigned RMSPE ratio, computed on
# each estimator's own counterfactual path. Beside it, as diagnosis only, is the
# rank on avoided energy use. The interrupted time series is left out because
# it is the trend baseline. The question is whether the methods that fit the
# baseline worst, and report the largest effects, also look the most
# significant.

# %%
distinct_estimators = [name for name in ESTIMATORS if name != "interrupted time series"]
inference_rows = []
for name in distinct_estimators:
    placebos = placebo_for_estimator(levels, "WA", registered, pre, post, ESTIMATORS[name])
    ratio_test = permutation_p_value(placebos, "rmspe_ratio")
    effect_test = permutation_p_value(placebos, "avoided_percent")
    inference_rows.append(
        {
            "estimator": name,
            "avoided %": comparison.loc[name, "avoided %"],
            "baseline fit, % of level": comparison.loc[name, "baseline fit, % of level"],
            "units fitted": ratio_test.n_units,
            "Washington's ratio": ratio_test.statistic,
            "median placebo ratio": float(
                placebos.loc[~placebos["is_treated"], "rmspe_ratio"].median()
            ),
            "RMSPE ratio rank": ratio_test.rank,
            "registered p": ratio_test.p_value,
            "avoided % rank": effect_test.rank,
            "p on avoided %": effect_test.p_value,
            "floor": ratio_test.smallest_attainable,
        }
    )
estimator_inference = (
    pd.DataFrame(inference_rows).set_index("estimator").sort_values("avoided %", ascending=False)
)
estimator_inference.round(3)

# %% [markdown]
# **Significance tracks the estimator, not the truth, and here it points the
# wrong way.** Three methods reject at the 10% level on the registered
# statistic: synthetic difference in differences (p = 0.025), two-way fixed
# effects (0.050) and the structural time series (0.075). All three are in the
# group reporting 43.7% or more. The three lowest estimates, synthetic control,
# augmented synthetic control and matrix completion at 33.9% to 38.3%, do not
# come close (0.275 to 0.550). The trend baseline is the exception in the high
# group, at 0.200.
#
# Washington is not what changes. Its own ratio stays between 5.4 and 7.3 under
# every method. What changes is the placebo distribution: the median placebo
# ratio runs from 1.0 under synthetic difference in differences to 6.3 under
# matrix completion. The ratio divides reporting-period error by baseline
# error, so a method built to fit each state's baseline closely, as augmented
# synthetic control and matrix completion are, is consistent with giving every
# placebo a small denominator and a large ratio, and Washington then stands
# out less. Inference here measures how a method treats all 40 states. It
# cannot see the pre-trend bias that notebook `04` found, because that bias is
# in Washington's estimate alone.
#
# On avoided energy use Washington ranks first or second under every method,
# which is the one result that holds across all seven. It is reported as
# diagnosis, as in notebook `05`, not as the registered test.

# %% [markdown]
# ## How much is the estimator, and how much is the design?
#
# The question the project set out to answer. With a balanced grid it has an
# arithmetic answer rather than a rhetorical one.

# %%
grand_mean = grid["avoided"].mean()
estimator_mean = grid.groupby("estimator")["avoided"].transform("mean")
design_mean = grid.groupby("design")["avoided"].transform("mean")
total = float(((grid["avoided"] - grand_mean) ** 2).sum())

decomposition = pd.Series(
    {
        "estimator explains": ((estimator_mean - grand_mean) ** 2).sum() / total * 100,
        "design explains": ((design_mean - grand_mean) ** 2).sum() / total * 100,
        "interaction and residual": (
            total
            - ((estimator_mean - grand_mean) ** 2).sum()
            - ((design_mean - grand_mean) ** 2).sum()
        )
        / total
        * 100,
    },
    name="share of variation in the 48-cell grid, %",
)
print(
    f"spread across estimators at the registered design: "
    f"{table['registered'].max() - table['registered'].min():.1f} points"
)
print(
    f"spread across designs for the synthetic control:   "
    f"{table.loc['synthetic control'].max() - table.loc['synthetic control'].min():.1f} points"
)
decomposition.round(1).to_frame()

# %% [markdown]
# **Design explains more than estimator, and the interaction explains more than
# either.** Half the variation in the grid is neither a property of the method
# nor of the design but of the combination.
#
# That last part is the finding, and it is worse news than a clean answer would
# have been. It means there is no estimator that is uniformly robust to design
# choices and no design that makes the estimator choice safe. Matrix completion
# ranges from 17% to 67% across these six designs, a fifty point swing, while
# the trend baseline ranges from 28% to 53%. A reader cannot be told "use this
# method and the design matters less", because it does not.
#
# The practical consequence for an M&V report is that a sensitivity analysis
# varying the estimator, with the design held fixed, understates the
# uncertainty by roughly half. Both have to be varied together.

# %%
per_estimator = (table.max(axis=1) - table.min(axis=1)).rename("range across designs")
per_design = (table.max() - table.min()).rename("range across estimators")
pd.concat(
    [
        per_estimator.sort_values(ascending=False).to_frame().assign(kind="estimator"),
        per_design.sort_values(ascending=False)
        .to_frame()
        .rename(columns={"range across estimators": "range across designs"})
        .assign(kind="design"),
    ]
).round(1)

# %% [markdown]
# ## Placebo tests across the design grid
#
# The grid's other 35 cells are estimates too, so each gets the same placebo
# test as the registered column above, on the same registered statistic: the
# unsigned RMSPE ratio on each estimator's own path, refitted with each donor
# of that design standing in as treated. The registered column reuses the
# results above. This is the slowest cell in the repo, almost all of it
# synthetic difference in differences, which takes about a second per fit.

# %%
grid_tests = []
for design, (matrix, pool, window) in designs.items():
    for name in distinct_estimators:
        if design == "registered":
            registered_p = estimator_inference.loc[name, "registered p"]
            avoided_p = estimator_inference.loc[name, "p on avoided %"]
        else:
            row = variant_row(
                design,
                placebo_for_estimator(matrix, "WA", pool, pre, window, ESTIMATORS[name]),
            )
            registered_p, avoided_p = row["registered p"], row["p on avoided %"]
        grid_tests.append(
            {
                "design": design,
                "estimator": name,
                "registered p": registered_p,
                "p on avoided %": avoided_p,
            }
        )
grid_tests = pd.DataFrame(grid_tests)
grid_p = grid_tests.pivot_table(index="estimator", columns="design", values="registered p")[
    list(designs)
]
print(
    "cells rejecting at 10% on the registered statistic: "
    f"{int((grid_tests['registered p'] <= 0.10).sum())} of {len(grid_tests)}"
)
print(
    "cells rejecting at 10% on avoided energy use:        "
    f"{int((grid_tests['p on avoided %'] <= 0.10).sum())} of {len(grid_tests)}",
    end="\n\n",
)
grid_p.loc[estimator_inference.index].round(3)

# %% [markdown]
# **Across the whole grid the registered test rejects in 16 of 42 cells, and
# where it does is a property of the estimator and the window, not of the
# answer.** Synthetic difference in differences rejects in five of its six
# designs, two-way fixed effects and the structural time series in four each.
# The synthetic control rejects only when the reporting period is cut at 2005,
# where the effect is largest, and only just, at 0.100. Matrix completion
# rejects in one cell, the secondary outcome, which is the cell where it
# reports 67% against 21% to 36% for everything else.
#
# Avoided energy use is far less discriminating: Washington is extreme in 39
# of the 42 cells. Every method, under every design, finds that Washington
# fell more than almost any untreated state. What they disagree about is how
# much of that fall the comparison accounts for, and the placebo test cannot
# settle that, because it asks how unusual the answer is, not whether it is
# right.

# %% [markdown]
# ## Every design lever this project has measured, on one scale
#
# The grid above holds five levers. Earlier notebooks measured others that do
# not fit in it, and the comparison is the point of the whole project, so every
# lever is put on the same measure (`mvbaseline.levers`).
#
# Each lever has a **default**, the choice this study made or the pooled version
# of the same estimator, and the **alternatives** the project actually examined.
# The measure is the absolute shift in the headline, in percentage points,
# between each alternative and the default, summarised by its median and its
# largest value. Two tempting measures are avoided on purpose. A range (largest
# answer minus smallest) grows with the number of alternatives, so a lever with
# 39 alternatives would outrank a two-way switch whatever their real influence.
# A change in the average across estimators lets opposite movements cancel and
# hides a single estimator moving a long way.
#
# The alternatives from notebooks `03` and `04` are read from the results files
# those notebooks wrote, so nothing here is retyped.

# %%
donor_pool_results = read_results("donor_pool")
did_results = read_results("did")
distinct = [name for name in table.index if name != "interrupted time series"]
registered_column = table.loc[distinct, "registered"]
# The trend baseline uses no donors, so donor levers cannot move it; including
# its zero shift would understate those levers.
uses_donors = [name for name in distinct if name != "ASHRAE G14 baseline"]


def from_prefix(results, prefix):
    return [value for key, value in results.items() if key.startswith(prefix)]


levers = pd.DataFrame(
    [
        summarise_shifts(
            "which single comparator, if using DiD (notebook 04)",
            "all 39 donors pooled (two-way fixed effects)",
            shifts_from(did_results["twfe_avoided_percent"], from_prefix(did_results, "pairwise_")),
        ),
        summarise_shifts(
            "which matching criterion picks the comparator (notebook 04)",
            "all 39 donors pooled (two-way fixed effects)",
            shifts_from(
                did_results["twfe_avoided_percent"], from_prefix(did_results, "criterion_")
            ),
        ),
        summarise_shifts(
            "which estimator, at the registered design",
            "synthetic control",
            shifts_from(
                table.loc["synthetic control", "registered"],
                registered_column.drop("synthetic control"),
            ),
        ),
        summarise_shifts(
            "reporting period end, 2005 or 2015",
            "2010, each estimator",
            np.concatenate(
                [
                    paired_shifts(registered_column, table.loc[distinct, "reporting to 2005"]),
                    paired_shifts(registered_column, table.loc[distinct, "reporting to 2015"]),
                ]
            ),
        ),
        summarise_shifts(
            "outcome series, ESICB or TEICB",
            "ESICB, each estimator",
            paired_shifts(registered_column, table.loc[distinct, "secondary outcome"]),
        ),
        summarise_shifts(
            "leave one weighted donor out (notebook 03)",
            "registered synthetic control",
            shifts_from(
                donor_pool_results["registered_avoided_percent"],
                from_prefix(donor_pool_results, "loo_"),
            ),
        ),
        summarise_shifts(
            "scale-free or level matching (notebook 03)",
            "level matching, synthetic control",
            shifts_from(
                donor_pool_results["registered_avoided_percent"],
                [donor_pool_results["scale_free_avoided_percent"]],
            ),
        ),
        summarise_shifts(
            "dropping the top-weighted donor",
            "registered pool, each donor-based estimator",
            paired_shifts(
                registered_column[uses_donors], table.loc[uses_donors, "drop top donor (PA)"]
            ),
        ),
        summarise_shifts(
            "donor pool exclusion rule, ADR-0003",
            "registered pool, each donor-based estimator",
            paired_shifts(
                registered_column[uses_donors], table.loc[uses_donors, "unrestricted pool"]
            ),
        ),
    ]
).set_index("lever")
levers = levers.sort_values("median shift", ascending=False)
estimator_rank = levers.index.get_loc("which estimator, at the registered design") + 1
pool_rank = levers.index.get_loc("donor pool exclusion rule, ADR-0003") + 1
print(
    f"levers ranked by median shift: estimator choice {estimator_rank} of {len(levers)}, "
    f"donor pool rule {pool_rank} of {len(levers)}"
)
levers.round(1)

# %%
fig, ax = plt.subplots(figsize=(9.5, 5.0), constrained_layout=True)

colours = [
    PALETTE["emphasis"] if "estimator" in label else PALETTE["donor"] for label in levers.index
]
positions = np.arange(len(levers))[::-1]
ax.barh(positions, levers["median shift"].to_numpy(), color=colours, height=0.62)
ax.scatter(
    levers["largest shift"].to_numpy(),
    positions,
    marker="|",
    s=160,
    color=PALETTE["reference_line"],
    label="largest shift",
    zorder=3,
)
for position, value in zip(positions, levers["median shift"].to_numpy(), strict=True):
    ax.annotate(
        f"{value:.1f}",
        xy=(value, position),
        xytext=(5, 0),
        textcoords="offset points",
        va="center",
        fontsize=9,
    )
ax.set_yticks(positions)
ax.set_yticklabels(levers.index, fontsize=9)
ax.set_xlabel("absolute shift in avoided energy use from the default (percentage points)")
ax.set_title(
    f"By median shift the estimator choice is lever {estimator_rank} of {len(levers)}, "
    f"the donor pool rule {pool_rank}"
)
ax.legend(loc="lower right", fontsize=9)
fig.savefig(PATHS.figures / "compare_design_levers.png", dpi=200)
plt.show()

# %% [markdown]
# **The hypothesis this project set out to test is refuted, with one
# qualification.** It expected the donor pool decision to dominate the
# estimator choice. By median shift across the estimators that use donors, the
# donor pool exclusion rule, the one this project wrote an ADR about and spent
# notebook `03` defending, is the **smallest** lever on the list at 1.6 points,
# against 6.0 for the choice of estimator. The qualification is its largest
# shift: 12.8 points, from matrix completion, more than the estimator lever's
# own worst case. The rule barely matters to most methods and a great deal to
# one, which is the interaction the variance decomposition above already found.
#
# Three levers move the answer more than the estimator does. Which outcome
# series is reported comes first, at a median 13.6 points, partly because
# industrial electricity and total industrial energy are different quantities.
# Choosing a single comparison state, which is what a two-period difference in
# differences asks an analyst to do, shifts the answer by a median 8.4 points
# and up to 48.2. Nothing in a methods section usually records which state was
# chosen or why.
#
# The reporting period deserves particular notice because it is the least
# discussed of all of them. Ending in 2005 or 2015 instead of 2010 shifts the
# estimates by a median 7.5 points and up to 16.6, more than the choice of
# estimator by the same measure. Notebook `04` showed why: the effect decays,
# and Washington is back inside the placebo band by 2010. An M&V report that
# quietly picks a reporting window has made a decision larger than the one it
# agonises over when choosing between synthetic control and difference in
# differences.

# %% [markdown]
# ## The one external check that discriminates between them
#
# Nothing above says which estimate is right. The engineering non-routine
# adjustment from notebook `02` can, at least at one end. Washington's six
# smelters carried roughly 1.07 million tonnes of capacity, implying 47,000 to
# 62,000 billion Btu a year at published specific energy consumption. It
# depends on no donor pool, no counterfactual and no estimator.
#
# An estimate whose annual gap exceeds that range is claiming more avoided energy
# than the curtailed plants could physically have consumed.

# %%
ceiling = pd.DataFrame(
    {
        "annual gap, bBtu": comparison["annual gap, bBtu"],
        "% of the deemed high estimate": comparison["annual gap, bBtu"]
        / deemed.high_billion_btu
        * 100,
        "exceeds the physical ceiling": comparison["above engineering ceiling"],
    }
).sort_values("annual gap, bBtu", ascending=False)
print(f"engineering range: {deemed.low_billion_btu:,.0f} to {deemed.high_billion_btu:,.0f} bBtu/yr")
ceiling.round(1)

# %% [markdown]
# **Two of the seven distinct methods exceed the physical ceiling.** Three rows
# are flagged, but two of them are the trend baseline appearing under both its
# names, so the offenders are the trend baseline and two-way fixed effects.
# They are exactly the methods at the top of the fit-versus-effect chart, and
# they credit the curtailment with 109% to 111% of the energy every shuttered
# smelter could have drawn at full utilisation for a full year.
#
# That is not a close call about modelling taste. It is an external bound, and
# it rejects the top of the range. The methods that survive it are the ones
# that weight donors to reproduce the baseline, which is the same family the
# correlation of 0.78 already pointed at, reached by an argument that shares no
# assumptions with it.

# %% [markdown]
# ## Where the comparison breaks down
#
# One cell of the grid deserves reporting rather than burying.

# %%
secondary_column = (
    grid[grid["design"] == "secondary outcome"]
    .set_index("estimator")[["avoided", "pre_fit"]]
    .sort_values("pre_fit")
)
print("every estimator on the secondary outcome, ordered by baseline fit:")
secondary_column.round(2)

# %% [markdown]
# Matrix completion reports **67% on the secondary outcome**, against a range
# of 21% to 36% for every other method on the same series, and it does so on
# the *best* baseline fit of any estimator in that column at about 5%.
#
# The cause is structural and worth naming. Every other donor-based method here
# constrains the counterfactual to a convex combination of observed units, so
# it can never be more extreme than the donors. Matrix completion has no such
# constraint: it fits latent factors and extrapolates. On the noisier
# total-energy series it extrapolates Washington's counterfactual far above
# anything in the panel, and the baseline fit gives no warning at all.
#
# This is the fourth time in this project that a fit statistic has pointed the
# wrong way. Notebook `02` found ASHRAE Guideline 14 passing 34 of 39 untreated
# states. Notebook `03` found the contaminated donor pool fitting better than
# the clean one. Notebook `05` found the treated unit penalised for a mediocre
# fit by a test statistic that divides by it. The pattern is always the same:
# fit is measured where the treatment is absent, and the quantity of interest
# lives where it is not.

# %% [markdown]
# The headline numbers, written to `reports/results_model_comparison.json` so
# the README and the published site read them rather than retyping them.

# %%
written = write_results(
    "model_comparison",
    {
        "estimators": len(fitted),
        "designs": len(designs),
        "estimator_spread_points": float(table["registered"].max() - table["registered"].min()),
        "fit_effect_correlation": correlation,
        **{
            f"registered_p_{name}": estimator_inference.loc[name, "registered p"]
            for name in estimator_inference.index
        },
    },
)
print(f"wrote {written.relative_to(PATHS.root).as_posix()}")

# %% [markdown]
# ---
# ## Closing
#
# **Finding:** the estimator choice shifts the headline by a median 6.0
# percentage points from the synthetic control, and up to 10.8, which makes it
# the fourth of nine design levers on one common measure. The levers above it
# are the ones least likely to appear in a methods section.
#
# **Seven distinct estimators, not eight.** The interrupted time series with a
# level and slope shift is algebraically the ASHRAE Guideline 14 trend
# baseline. Their agreement is an identity, not corroboration, and a test now
# asserts it.
#
# **The spread is one axis rather than seven opinions.** Across the seven
# methods the correlation between baseline fit and reported effect is 0.78.
# Methods with no comparison group, and the one that has a comparison group but
# weights it equally, fit the baseline worst and report about 49%. Methods that
# choose donor weights to reproduce the baseline report 34% to 38%. About
# 12.5 of the 15.2 points is that single distinction, which notebook `04`
# had already isolated as a pre-trend the design either corrects or charges to
# the intervention.
#
# **Inference does not rescue the comparison.** Put through the same placebo
# test, three of the seven reject at the 10% level on the registered statistic,
# and all three are among the higher estimates; the three lowest do not. Across
# the full grid 16 of 42 cells reject, clustered by estimator and by reporting
# window. What moves the p-value is how each method treats the placebo states,
# not how right it is about Washington.
#
# **Design explains more of the grid than the estimator, and the interaction
# explains more than either.** Estimator 21%, design 28%, interaction and
# residual 51%. There is no uniformly robust method and no design that makes
# the method safe, so a sensitivity analysis that varies only the estimator
# sees about a fifth of the variation in the grid.
#
# **The registered hypothesis is refuted, with a qualification.** By median
# shift the donor pool exclusion rule is the smallest lever measured, at 1.6
# points, but it moves matrix completion by 12.8. What dominates instead is the
# outcome series, the single comparison state and the reporting period end
# date, which are routinely left unrecorded.
#
# **An external bound rejects the top of the range.** Two of the seven methods,
# the trend baseline and two-way fixed effects, imply annual avoided energy use larger
# than the deemed load of every smelter Washington shut, which is impossible
# regardless of how the estimate was produced. They are the same methods the
# fit-versus-effect relationship identified, reached by an argument that shares
# none of its assumptions. The estimate this project reports, 38.3%, sits at
# 71% of the engineering range's high end.
#
# **Next:** `07_second_case` takes the portable version of all of this to an
# event where the effect is small and may be zero, Washington's Initiative 937,
# and registers the test statistic in advance, which notebook `05` established
# nobody did the first time.
