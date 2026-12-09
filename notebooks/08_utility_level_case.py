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
# # 08 A utility-level design for Initiative 937
#
# **Question this notebook answers:** with Washington's own small utilities as
# the comparison group, does Initiative 937 show an effect that the state-level
# design in notebook `07` could not see?
#
# **Consumes:** the EIA-861 annual files in `data/raw/eia861/`, and the treated
# and comparison utilities frozen in `mvbaseline.config` by ADR-0009's stage-2
# amendment before any sales figure was read.
#
# **Produces:** the registered two-way fixed effects estimate with
# randomization inference, the event study and its pre-trend checks, placebo in
# time, the registered detection rule applied, and the secondary analyses.
# Charts in `reports/figures/`; headline numbers in
# `reports/results_utility_case.json`.
#
# **Runtime:** About a minute, most of it reading the EIA workbooks.
#
# ---
#
# Initiative 937 binds only a *qualifying utility*, one with more than 25,000
# customers in Washington. That gives a comparison the state-level design never
# had: Washington utilities below the threshold, in the same state, on the
# same hydro system and under the same weather, that the mandate does not
# reach. Every choice below was fixed in ADR-0009 before this notebook read a
# sales figure.

# %%
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from mvbaseline.config import (
    EIA937_ANTICIPATION_YEARS,
    EIA937_BASELINE_END,
    EIA937_MINIMUM_CUSTOMERS,
    EIA937_QUALIFYING_THRESHOLD,
    EIA937_REPORTING_END,
    EIA937_REPORTING_START,
    EIA937_UTILITY_BASELINE_START,
    EIA937_UTILITY_COMPARISON,
    EIA937_UTILITY_TREATED,
    PATHS,
)
from mvbaseline.eia861 import (
    design_stage_selection,
    merged_utilities,
    read_design_fields,
    utility_panel,
)
from mvbaseline.plotting import PALETTE, set_style
from mvbaseline.results import write_results
from mvbaseline.synth import fit_synthetic_control
from mvbaseline.utility_case import (
    avoided_percent,
    gap_slope,
    group_did,
    group_event_study,
    randomization_inference,
)

PATHS.ensure()
set_style()

pre = list(range(EIA937_UTILITY_BASELINE_START, EIA937_BASELINE_END + 1))
post = list(range(EIA937_REPORTING_START, EIA937_REPORTING_END + 1))
years = list(range(EIA937_UTILITY_BASELINE_START, EIA937_REPORTING_END + 1))
treated = list(EIA937_UTILITY_TREATED)
controls = list(EIA937_UTILITY_COMPARISON)
#: The registered randomization inference: 10,000 draws, fixed seed.
DRAWS, SEED = 10_000, 937
print(f"baseline {pre[0]} to {pre[-1]}, withheld {EIA937_ANTICIPATION_YEARS}, ")
print(f"reporting {post[0]} to {post[-1]}")
print(f"treated {len(treated)}, comparison {len(controls)}")

# %% [markdown]
# ## The design, reproduced from the raw files
#
# The groups in `mvbaseline.config` were frozen from design-stage fields only:
# identifiers, flags and customer counts. Before anything else, the same
# selection is run again from the raw files and checked against the frozen
# lists. If the files or the code had changed, this cell would stop the
# notebook rather than let a different design through.

# %%
design = pd.concat([read_design_fields(y) for y in years], ignore_index=True)
selection = design_stage_selection(
    design,
    threshold=EIA937_QUALIFYING_THRESHOLD,
    reference_year=2006,
    baseline_end=EIA937_BASELINE_END,
    reporting_years=post,
    earliest_start=1990,
    latest_start=1997,
    minimum_customers=EIA937_MINIMUM_CUSTOMERS,
    minimum_comparison=5,
    merged=merged_utilities(),
)
assert selection["treated"] == sorted(treated), "treated group no longer reproduces"
assert selection["comparison"] == sorted(controls), "comparison group no longer reproduces"
assert selection["baseline_start"] == EIA937_UTILITY_BASELINE_START

names = design.groupby("utility_number")["utility_name"].last()
excluded = pd.DataFrame(
    {
        "utility": names.reindex(list(selection["excluded"])).to_numpy(),
        "reason": list(selection["excluded"].values()),
    },
    index=pd.Index(list(selection["excluded"]), name="EIA utility number"),
)
print(f"the frozen groups reproduce; {len(excluded)} utilities excluded, listed below")
excluded.sort_values("reason")

# %% [markdown]
# ## The panel
#
# Residential and commercial sales and customers for the 31 utilities, every
# year from 1990 to 2024, distribution rows only. ADR-0009 also requires
# positive residential sales in every baseline and reporting year; the cell
# checks it and would drop and list any utility that failed. The commercial
# outcome needs positive commercial sales too, and a utility failing that is
# dropped from the secondary outcome only.

# %%
panel = utility_panel(treated + controls, years)


def per_customer(cls: str) -> pd.DataFrame:
    sales = panel.pivot_table(index="year", columns="utility_number", values=f"{cls}_sales")
    customers = panel.pivot_table(index="year", columns="utility_number", values=f"{cls}_customers")
    return sales / customers


residential = per_customer("residential")
commercial = per_customer("commercial")
panel_years = pre + post
failing = [u for u in treated + controls if not (residential.loc[panel_years, u] > 0).all()]
commercial_failing = [
    u for u in treated + controls if not (commercial.loc[panel_years, u] > 0).all()
]
print(f"utilities failing the residential panel rule: {failing or 'none'}")
print(f"utilities dropped from the commercial outcome: {commercial_failing or 'none'}")
treated = [u for u in treated if u not in failing]
controls = [u for u in controls if u not in failing]
log_residential = np.log(residential[treated + controls])
commercial_units = [u for u in treated + controls if u not in commercial_failing]
log_commercial = np.log(commercial[commercial_units])

# %% [markdown]
# ## What the raw series looks like
#
# Residential electricity per customer, the simple mean of each group, before
# any estimator.

# %%
groups = pd.DataFrame(
    {
        "treated mean, MWh per customer": residential[treated].mean(axis=1),
        "comparison mean, MWh per customer": residential[controls].mean(axis=1),
    }
)
groups["gap, %"] = (
    groups["treated mean, MWh per customer"] / groups["comparison mean, MWh per customer"] - 1
) * 100
groups.loc[[1990, 1995, 2000, 2006, 2009, 2010, 2015, 2020, 2024]].round(2)

# %% [markdown]
# The two groups start almost level: in 1990 the qualifying utilities used
# 0.85% less per customer than the comparison group. By 2006 the gap is 3.4%,
# and by 2024 it is 5.7%. The question the estimator answers is how much of
# the widening after 2010 is beyond what the baseline already showed.

# %%
fig, ax = plt.subplots(figsize=(9.5, 4.6), constrained_layout=True)
ax.axvspan(pre[0] - 0.5, pre[-1] + 0.5, color=PALETTE["baseline"], zorder=0)
ax.axvspan(post[0] - 0.5, post[-1] + 0.5, color=PALETTE["reporting"], zorder=0)
ax.plot(
    groups.index,
    groups.iloc[:, 0],
    color=PALETTE["treated"],
    lw=2.2,
    label=f"qualifying utilities ({len(treated)})",
)
ax.plot(
    groups.index,
    groups.iloc[:, 1],
    color=PALETTE["synthetic"],
    lw=2.2,
    ls="--",
    label=f"comparison utilities ({len(controls)})",
)
ax.axvline(EIA937_REPORTING_START - 0.5, color=PALETTE["reference_line"], lw=0.8, ls=":")
ax.set_xlabel("year")
ax.set_ylabel("residential electricity\n(MWh per customer)")
ax.set_title("Residential use per customer, qualifying and comparison utilities")
ax.legend(loc="upper right", fontsize=9)
fig.savefig(PATHS.figures / "utility_case_groups.png", dpi=200)
plt.show()

# %% [markdown]
# ## The registered estimate
#
# Two-way fixed effects on log residential use per customer, utility and year
# effects, one coefficient on treated times reporting period, utilities
# unweighted. With one adoption date this is the treated group's mean change
# minus the comparison group's, which is how `group_did` computes it and how a
# test checks it against the regression. The anticipation years 2007 to 2009
# are in neither period.

# %%
estimate = group_did(log_residential, treated, controls, pre, post)
inference = randomization_inference(
    log_residential, treated, controls, pre, post, draws=DRAWS, seed=SEED
)
print(f"coefficient: {estimate:+.4f} in logs")
print(f"avoided energy use: {avoided_percent(estimate):.1f}%")
print(
    f"randomization p-value, one-sided towards reduced use: {inference['p_value']:.4f} "
    f"(floor {inference['floor']:.4f}, {DRAWS:,} draws)"
)

# %% [markdown]
# **The registered estimate is 1.4% avoided, and it does not reject.** One
# random reassignment in three produces a larger reduction (p = 0.352). Against
# the floor of 0.0001 that 10,000 draws allow, this is not close.

# %% [markdown]
# ## The event study and the pre-trend
#
# The per-year gap between the groups, in logs, set to zero in 2006, with a
# band from the same path under random reassignment of treatment. Notebook
# `07` showed a single line through a baseline can hide a break, so ADR-0009
# registered the baseline slope on the whole baseline and on the sub-windows
# 1990 to 2001 and 2002 to 2006.

# %%
study = group_event_study(
    log_residential, treated, controls, EIA937_BASELINE_END, draws=1000, seed=SEED
)
slopes = pd.DataFrame(
    [
        {
            "window": f"{w[0]}-{w[-1]}",
            **dict(
                zip(("slope, log points/yr", "r-squared"), gap_slope(study["gap"], w), strict=True)
            ),
        }
        for w in (pre, list(range(1990, 2002)), list(range(2002, 2007)))
    ]
).set_index("window")
print(slopes.round(3).to_string(), end="\n\n")
study.loc[[1990, 1995, 2000, 2004, 2006, 2008, 2010, 2012, 2015, 2020, 2024]].mul(100).round(1)

# %% [markdown]
# **This comparison group passes the test the state-level one failed.** The
# baseline slope is -0.08 log points a year with an r-squared of 0.06, and
# neither sub-window shows a break: -0.12 from 1990 to 2001 and +0.06 from 2002
# to 2006, both with r-squared below 0.05. Notebook `07`'s state comparison
# drifted at 2.1 log points a year with an r-squared of 0.96. Washington's own
# small utilities are the parallel comparison the states never were.
#
# After 2010 the gap stays inside the randomization band in every year shown
# and drifts down slowly to -2.8 log points by 2024. There is no step at 2010
# and no visible break from the baseline path.

# %%
fig, ax = plt.subplots(figsize=(9.5, 4.6), constrained_layout=True)
ax.fill_between(
    study.index,
    study["band 5th"] * 100,
    study["band 95th"] * 100,
    color=PALETTE["donor"],
    alpha=0.35,
    label="randomization band, 5th to 95th",
)
ax.plot(
    study.index,
    study["gap"] * 100,
    color=PALETTE["treated"],
    lw=2.2,
    label="qualifying minus comparison",
)
ax.axhline(0, color=PALETTE["reference_line"], lw=0.8)
ax.axvline(EIA937_REPORTING_START - 0.5, color=PALETTE["reference_line"], lw=0.8, ls=":")
ax.set_xlabel("year")
ax.set_ylabel("gap in log residential use\nper customer (log points)")
ax.set_title("The gap between qualifying and comparison utilities, set to zero in 2006")
ax.legend(loc="lower left", fontsize=9)
fig.savefig(PATHS.figures / "utility_case_event_study.png", dpi=200)
plt.show()

# %% [markdown]
# ## Placebo in time
#
# The same estimator with the intervention backdated to 1996, 1999 and 2002,
# inside the baseline where nothing happened. Each pretend case uses the
# baseline years before the pretend date and the years from it to 2006.
# ADR-0009 requires the real estimate to exceed the largest effect this
# invents before an effect is called detected.

# %%
backdated = pd.DataFrame(
    [
        {
            "pretend treatment year": year,
            "manufactured avoided %": avoided_percent(
                group_did(
                    log_residential,
                    treated,
                    controls,
                    list(range(pre[0], year)),
                    list(range(year, EIA937_BASELINE_END + 1)),
                )
            ),
        }
        for year in (1996, 1999, 2002)
    ]
).set_index("pretend treatment year")
noise_floor = float(backdated["manufactured avoided %"].abs().max())
print(f"largest backdated effect, in absolute value: {noise_floor:.1f}%", end="\n\n")
backdated.round(2)

# %% [markdown]
# Backdating invents almost nothing here, at most 0.6%, against 5.4% for the
# state design in notebook `07`. A flat pre-trend leaves little for a pretend
# treatment to pick up, so this design could see a much smaller effect than the
# state comparison could.

# %% [markdown]
# ## The registered detection rule
#
# Detected only if the registered p-value is below 0.05 **and** the estimate
# exceeds the largest backdated effect.

# %%
real_avoided = avoided_percent(estimate)
detected = inference["p_value"] < 0.05 and real_avoided > noise_floor
pd.Series(
    {
        "avoided energy use, %": round(real_avoided, 2),
        "registered p-value": round(inference["p_value"], 4),
        "p below 0.05": inference["p_value"] < 0.05,
        "largest backdated effect, %": round(noise_floor, 2),
        "estimate exceeds it": real_avoided > noise_floor,
        "detected under ADR-0009": detected,
    },
    name="registered result",
).to_frame()

# %% [markdown]
# **Not detected.** The estimate clears the noise floor, 1.4% against 0.6%,
# but fails the p-value, 0.352 against 0.05. Under the rule ADR-0009 fixed
# before any sales figure was read, Initiative 937 has no detectable effect on
# residential use per customer at the qualifying utilities, relative to
# Washington's non-qualifying ones.

# %% [markdown]
# ## Secondary analyses
#
# Registered as secondary in ADR-0009, reported whatever they show: the same
# estimate weighted by each utility's baseline-mean residential customers; a
# synthetic control of the customer-weighted treated aggregate built from the
# comparison utilities; and the commercial outcome.

# %%
customers = panel.pivot_table(
    index="year", columns="utility_number", values="residential_customers"
)
weights = customers.loc[pre].mean()
weighted = randomization_inference(
    log_residential, treated, controls, pre, post, draws=DRAWS, seed=SEED, weights=weights
)

aggregate = (
    panel[panel["utility_number"].isin(treated)]
    .groupby("year")[["residential_sales", "residential_customers"]]
    .sum()
)
synthetic_matrix = residential[controls].copy()
synthetic_matrix["QUALIFYING"] = aggregate["residential_sales"] / aggregate["residential_customers"]
synthetic = fit_synthetic_control(synthetic_matrix, "QUALIFYING", controls, pre, post)

commercial_inference = randomization_inference(
    log_commercial,
    [u for u in treated if u in commercial_units],
    [u for u in controls if u in commercial_units],
    pre,
    post,
    draws=DRAWS,
    seed=SEED,
)
secondary = pd.DataFrame(
    [
        {
            "analysis": "residential, customer-weighted",
            "avoided %": avoided_percent(weighted["coefficient"]),
            "randomization p": weighted["p_value"],
        },
        {
            "analysis": "residential, synthetic control of the treated aggregate",
            "avoided %": synthetic.avoided_percent,
            "randomization p": np.nan,
        },
        {
            "analysis": "commercial, unweighted",
            "avoided %": avoided_percent(commercial_inference["coefficient"]),
            "randomization p": commercial_inference["p_value"],
        },
    ]
).set_index("analysis")
print(
    "synthetic control weights: "
    + ", ".join(
        f"{names[u]} {w:.2f}"
        for u, w in synthetic.weights[synthetic.weights > 0.01].sort_values(ascending=False).items()
    ),
    end="\n\n",
)
secondary.round(4)

# %% [markdown]
# **The secondary analyses point somewhere the primary does not, and they are
# reported as secondary.** Weighting by baseline customers gives 8.1% avoided,
# p = 0.034. The synthetic control of the qualifying utilities' combined
# residential use per customer gives 6.1%, built mostly from Modern Electric
# Water, Pacific County PUD, Klickitat PUD and Centralia. Both say the large
# utilities, the ones that dominate a customer-weighted average, cut more than
# the small ones did.
#
# That is a pattern worth a registered test of its own, not a finding. The
# weighted estimate was registered as secondary, the detection rule was
# registered for the unweighted primary only, and choosing the weighted result
# after seeing both would be exactly the specification shopping this repo was
# built to avoid. It is also confounded with size: the largest qualifying
# utilities are urban, and urban residential use can move for reasons that
# have nothing to do with the mandate.
#
# The commercial outcome goes the other way, -7.5% (a relative increase), at
# p = 0.634. Commercial customer counts are a poorer denominator than
# residential ones, since one customer can be a corner shop or a hospital.

# %% [markdown]
# The headline numbers, written to `reports/results_utility_case.json` so the
# README and the published site read them rather than retyping them.

# %%
written = write_results(
    "utility_case",
    {
        "treated": len(treated),
        "comparison": len(controls),
        "avoided_percent": real_avoided,
        "registered_p": inference["p_value"],
        "p_floor": inference["floor"],
        "backdating_max_percent": noise_floor,
        "detected": int(detected),
        "weighted_avoided_percent": avoided_percent(weighted["coefficient"]),
        "weighted_p": weighted["p_value"],
        "synthetic_avoided_percent": synthetic.avoided_percent,
        "commercial_avoided_percent": avoided_percent(commercial_inference["coefficient"]),
        "commercial_p": commercial_inference["p_value"],
    },
)
print(f"wrote {written.relative_to(PATHS.root).as_posix()}")

# %% [markdown]
# ---
# ## Closing
#
# **Finding: no detectable effect of Initiative 937 on residential use per
# customer under the registered design, with a better comparison group than
# notebook `07` had.**
#
# The 16 qualifying utilities reduced residential use per customer 1.4% more
# than the 15 non-qualifying ones from 2010 to 2024, and one random reassignment
# in three does as well (p = 0.352). The comparison group is the right one: the
# baseline gap is flat, without the convergence that made the state comparison
# unusable, and backdating invents at most 0.6%. So unlike notebook `07`, this
# design could have seen a modest effect on the average utility. It did not.
#
# **The large utilities are where any effect would be.** Weighted by customers
# the estimate is 8.1% (p = 0.034), and the synthetic control of the qualifying
# aggregate gives 6.1%. That is a secondary result, reported because ADR-0009
# required it, not promoted because it looks better. It suggests a registered
# test of its own: the mandate's effect by utility size, with a design that
# separates size from urbanity.
#
# **What changes from notebook `07`.** The state null could not distinguish "no
# effect" from "a design too noisy to see one". This one can, at least for the
# typical utility: the noise floor fell from 5.4% to 0.6%, and the estimate
# still does not reject. ADR-0009's caveat stands: many comparison utilities
# buy power from Bonneville, which funds conservation regardless of the
# mandate, so this is the mandate's effect beyond that, a net-to-gross
# quantity.
