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
# # 01 Data and the traps in SEDS
#
# **Question this notebook answers:** What is in the State Energy Data System,
# and how does it mislead a careless reader?
#
# **Consumes:** `data/raw/seds/use_all_btu.csv`, fetched by
# `uv run mvbaseline fetch seds`.
#
# **Produces:** The analysis panel at `data/processed/panel.parquet`; three
# diagnostic charts in `reports/figures/`; and the evidence that notebook `03`
# uses to argue about the donor pool.
#
# **Runtime:** Under a minute.
#
# ---
#
# Every number in this project comes from one file. That file is well
# documented and widely used, and it will still hand back a wrong answer three
# separate ways if read at face value. This notebook walks each one, because
# the exploratory analysis that preceded this project fell into the first and
# built a synthetic control on the result.
#
# The three traps, in order of how much damage they do:
#
# 1. **Totals and components share a naming convention.** Summing what looks
#    like a category inflates it fourfold.
# 2. **The choice of series changes the headline by a factor of two**, and
#    both choices are defensible until you say what the mechanism was.
# 3. **SEDS is largely estimated, not metered.** It is a statistical product,
#    and an M&V audience will ask where the number came from.

# %%
import matplotlib.pyplot as plt
import pandas as pd

from mvbaseline.config import (
    ACTIVITY_PROXY_MSN,
    BASELINE_START,
    CONTAMINATED_DONORS,
    OUTCOME_MSN,
    PATHS,
    REPORTING_END,
    SECONDARY_OUTCOME_MSN,
    STRUCTURAL_EXCLUSIONS,
    TREATMENT_YEAR,
)
from mvbaseline.panel import balanced_panel, donor_pool
from mvbaseline.plotting import PALETTE, set_style
from mvbaseline.seds import SECTOR_TOTALS, load_seds, select_series

PATHS.ensure()
set_style()

seds = load_seds()
print(
    f"{len(seds):,} rows after melting, {seds['state'].nunique()} state codes, "
    f"{seds['msn'].nunique()} MSN codes, {seds['year'].min()} to {seds['year'].max()}"
)

# %% [markdown]
# ## What SEDS is, and what it is not
#
# SEDS is the EIA's reconciled state-level energy accounts. One row per state
# and series, one column per year, back to 1960. It is the closest thing to a
# utility bill for a whole state, which is why this study can borrow IPMVP
# Option C's whole-unit metering idea at all.
#
# It is **not** a meter reading. SEDS is built by allocating national and
# regional survey totals down to states using a documented but model-based
# methodology, then reconciling across fuels so the sector totals add up. For
# an M&V reader trained to ask where a number came from, that matters: the
# uncertainty in these figures is not sampling error around a measurement, it
# is allocation error around an estimate, and EIA does not publish a per-cell
# uncertainty.
#
# The whole file carries a single vintage stamp rather than per-row quality
# flags, so there is no way to tell an estimated cell from a surveyed one.

# %%
raw = pd.read_csv(PATHS.raw / "seds" / "use_all_btu.csv")
print(f"raw file: {raw.shape[0]:,} rows x {raw.shape[1]} columns")
print(f"vintage stamps present: {sorted(raw['Data_Status'].unique())}")
print(f"year columns: {raw.columns[3]} to {raw.columns[-1]}")

# %% [markdown]
# ## Reading an MSN code
#
# The whole first trap lives in this naming scheme. An MSN is five characters:
# two for the energy source, one for the sector, and two more for the unit and
# measure. `ESICB` is **E**lectricity **S**ales, **I**ndustrial sector,
# **C**onsumption in **B**illion Btu. `TEICB` is **T**otal **E**nergy for the
# same sector and unit.
#
# So `TEICB` and `ESICB` look like siblings. They are not. One is the parent of
# the other.

# %%
industrial = sorted(m for m in seds["msn"].unique() if m.endswith("ICB"))
print(f"{len(industrial)} codes end in ICB (industrial, billion Btu)")
print(f"published sector totals recognised by this project: {sorted(SECTOR_TOTALS)}")
print(f"\nfirst 12 industrial codes: {', '.join(industrial[:12])}")

# %% [markdown]
# ## Trap 1: summing a category adds the total to its own parts
#
# One of those codes is the published total and the rest are its components.
# Summing everything that ends in `ICB` therefore counts every Btu at least
# twice, and more where components nest inside each other.
#
# The cell below does it deliberately, for several states and years, so the
# scale of the error is visible rather than asserted.


# %%
def double_count_check(frame: pd.DataFrame, states: list[str], years: list[int]) -> pd.DataFrame:
    rows = []
    for state in states:
        for year in years:
            sub = frame[(frame["state"] == state) & (frame["year"] == year)]
            total = sub.loc[sub["msn"] == "TEICB", "value"]
            if total.empty:
                continue
            rows.append(
                {
                    "state": state,
                    "year": year,
                    "published TEICB": total.iloc[0],
                    "sum of all ICB codes": sub.loc[sub["msn"].str.endswith("ICB"), "value"].sum(),
                }
            )
    out = pd.DataFrame(rows)
    out["inflation"] = (out["sum of all ICB codes"] / out["published TEICB"]).round(2)
    return out


check = double_count_check(seds, ["WA", "OR", "TX", "OH"], [1990, 2000, 2010])
check

# %% [markdown]
# Between three and five times the true figure, depending on the state's fuel
# mix. It is not a rounding problem, and it does not cancel out: a state whose
# industrial energy is spread across many fuels inflates more than one
# dominated by a single fuel, so the error varies systematically across the
# very units a comparative study is trying to compare.
#
# That last point is what makes it dangerous rather than merely wrong. A
# constant multiplier would leave the shape of every series intact. This one
# distorts states relative to each other.

# %%
fig, ax = plt.subplots(figsize=(8.5, 3.6))
pivot = check.pivot_table(index="state", columns="year", values="inflation")
pivot.plot(kind="bar", ax=ax, color=[PALETTE["donor"], PALETTE["neutral"], PALETTE["emphasis"]])
ax.axhline(1.0, color=PALETTE["treated"], lw=1.4, ls="--")
ax.text(
    -0.45,
    1.06,
    "correct value",
    color=PALETTE["treated"],
    fontsize=8.5,
    va="bottom",
)
ax.set_ylabel("sum of ICB codes / published total")
ax.set_xlabel("state")
ax.tick_params(axis="x", rotation=0)
ax.legend(title="year", frameon=False, fontsize=8)
ax.set_title(
    "Summing SEDS component codes inflates industrial energy three to five times,\n"
    "and by a different factor in each state",
    loc="left",
    fontsize=10,
)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(PATHS.figures / "double_counting.png", dpi=200)
# fig

# %% [markdown]
# `mvbaseline.seds.select_series` takes one MSN code and cannot aggregate
# across codes, so this mistake is not reachable through the interface the rest
# of the project uses. `tests/test_seds.py` carries the arithmetic as a
# regression test. See ADR-0004.

# %% [markdown]
# ## Trap 2: the series you pick halves or doubles the headline
#
# With the totals sorted out, there is still a choice between total industrial
# energy and industrial electricity. Both are published totals. Both are
# defensible. They disagree by roughly a factor of two about the size of the
# 2001 event.

# %%
primary = select_series(seds, OUTCOME_MSN)
secondary = select_series(seds, SECONDARY_OUTCOME_MSN)

comparison = []
for code, frame in ((OUTCOME_MSN, primary), (SECONDARY_OUTCOME_MSN, secondary)):
    wa = frame[frame["state"] == "WA"].set_index("year")["value"]
    comparison.append(
        {
            "series": code,
            f"{TREATMENT_YEAR - 1}": round(wa[TREATMENT_YEAR - 1]),
            f"{TREATMENT_YEAR}": round(wa[TREATMENT_YEAR]),
            "change": f"{(wa[TREATMENT_YEAR] / wa[TREATMENT_YEAR - 1] - 1) * 100:+.1f}%",
        }
    )
pd.DataFrame(comparison).set_index("series")

# %% [markdown]
# The tie-break is the mechanism, not the size. Primary aluminum smelting is an
# electrolytic process: the load that vanished was electricity. Total
# industrial energy includes natural gas, coal and petroleum used by
# industries that were not curtailed, so it dilutes the signal with
# unaffected fuels.
#
# Electricity leads. Total energy is carried alongside in every notebook, so
# the headline is visibly not an artefact of picking the flattering series.

# %%
fig, ax = plt.subplots(figsize=(9, 4.4))
for code, frame, colour, width in (
    (OUTCOME_MSN, primary, PALETTE["treated"], 2.4),
    (SECONDARY_OUTCOME_MSN, secondary, PALETTE["neutral"], 1.8),
):
    wa = frame[frame["state"] == "WA"].set_index("year")["value"].loc[1990:2015]
    ax.plot(wa.index, wa / wa.loc[1999] * 100, color=colour, lw=width, label=code)

ax.axvline(TREATMENT_YEAR, color=PALETTE["reference_line"], lw=1, ls="--")
ax.axhline(100, color=PALETTE["reference_line"], lw=0.6, alpha=0.4)
ax.set_xlabel("year")
ax.set_ylabel("indexed to 1999 = 100")
ax.set_title(
    "Total industrial energy dilutes the shock with fuels the smelters never used",
    loc="left",
)
ax.legend(frameon=False, fontsize=9)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(PATHS.figures / "outcome_choice.png", dpi=200)
# fig

# %% [markdown]
# ## Trap 3: the panel has to be rectangular and positive
#
# Every estimator in notebook `06` assumes a balanced panel. A donor missing a
# year would otherwise be dropped or forward filled by whichever library saw it
# first, silently and differently in each case. `balanced_panel` raises instead.
#
# Positivity matters too, since several estimators work in logs. Checked rather
# than assumed.

# %%
pool = donor_pool(primary)
units = [*pool, "WA"]
years = range(BASELINE_START, REPORTING_END + 1)

panel = balanced_panel(primary, units, years)
print(f"panel: {len(panel):,} cells, {panel['state'].nunique()} units, {len(list(years))} years")
print(f"missing values: {int(panel['value'].isna().sum())}")
print(f"minimum value:  {panel['value'].min():,.0f} billion Btu")
print(f"zero or negative cells: {int((panel['value'] <= 0).sum())}")

# %% [markdown]
# ## What the donor pool decision actually costs
#
# ADR-0003 excluded ten states before any estimate existed: the three with
# curtailed smelters, plus the rest of the Western Interconnection, on the
# argument that the wholesale market which transmitted the shock is the
# interconnection rather than the state.
#
# That argument was made from the mechanism. This is the first look at whether
# the data agrees.

# %%
wide = primary.pivot_table(index="year", columns="state", values="value")
shock = ((wide.loc[TREATMENT_YEAR] / wide.loc[TREATMENT_YEAR - 1] - 1) * 100).round(1)
# Drop the national aggregate and the district, but keep the treated unit: the
# whole point of the chart below is where Washington sits among the others.
shock = shock.drop(labels=[s for s in STRUCTURAL_EXCLUSIONS if s != "WA"], errors="ignore")

excluded = shock.loc[[s for s in CONTAMINATED_DONORS if s in shock.index]].sort_values()
print(f"Change in {OUTCOME_MSN}, {TREATMENT_YEAR - 1} to {TREATMENT_YEAR}, excluded states:")
excluded.to_frame("percent change")

# %% [markdown]
# Three of the ten moved sharply. Montana fell further than Washington did, and
# Oregon and Idaho moved substantially. The other seven barely moved and two of
# them rose.
#
# Before reading that as an argument for a narrower pool, look at the states
# that were **not** excluded.

# %%
national = (wide.loc[TREATMENT_YEAR, "US"] / wide.loc[TREATMENT_YEAR - 1, "US"] - 1) * 100
print(f"national industrial electricity, {TREATMENT_YEAR}: {national:+.1f}%")
print(f"median state:                    {shock.median():+.1f}%\n")

worst = shock.sort_values().head(10).to_frame("percent change")
worst["status"] = [
    "treated" if s == "WA" else "excluded by ADR-0003" if s in CONTAMINATED_DONORS else "donor pool"
    for s in worst.index
]
worst

# %% [markdown]
# This is the table that matters, and it says something the excluded-states
# view alone would hide.
#
# 2001 was a national industrial recession. US industrial electricity fell
# 6.4% and the median state fell 3.5%. On top of that, five donor-pool states
# fell by more than 10%, and Minnesota fell 28%, further than Oregon, with no
# smelter curtailment and no Bonneville contract.
#
# Two things follow, and they pull against the naive reading in opposite
# directions.
#
# **A counterfactual is genuinely necessary.** A simple before and after
# comparison would charge the recession to the intervention. That is notebook
# `02`'s subject.
#
# **Donors cannot be screened on the outcome.** It is tempting to drop states
# that fell in 2001 and keep the flat ones, and it would be a serious error.
# Selecting controls on the dependent variable guarantees a counterfactual that
# stays high, and therefore guarantees a large estimated effect, whatever the
# truth is. The apparent precision would be manufactured entirely by the
# screening rule.
#
# ADR-0003 selected on mechanism instead: membership of the Western
# Interconnection, decided before any of these numbers existed. That rule keeps
# Minnesota, which fell hard, and drops Colorado, which rose. It looks worse
# against this table than an outcome-based rule would, and it is the only one
# that is defensible. It stands, and notebook `03` reports the estimate under
# both the registered pool and a narrower smelter-only pool so the sensitivity
# is visible rather than assumed away.

# %%
fig, ax = plt.subplots(figsize=(11, 4.4))
ordered = shock.sort_values()
colours = [
    PALETTE["treated"]
    if s == "WA"
    else PALETTE["emphasis"]
    if s in CONTAMINATED_DONORS
    else PALETTE["donor"]
    for s in ordered.index
]
ax.bar(ordered.index, ordered.to_numpy(), color=colours)
ax.axhline(0, color=PALETTE["reference_line"], lw=0.8)
ax.set_ylabel(f"percent change in {OUTCOME_MSN}")
ax.set_xlabel(f"state, sorted by {TREATMENT_YEAR} change")
ax.tick_params(axis="x", rotation=90, labelsize=7)
handles = [
    plt.Rectangle((0, 0), 1, 1, color=PALETTE["treated"], label="WA (treated)"),
    plt.Rectangle((0, 0), 1, 1, color=PALETTE["emphasis"], label="excluded by ADR-0003"),
    plt.Rectangle((0, 0), 1, 1, color=PALETTE["donor"], label="donor pool"),
]
ax.legend(handles=handles, frameon=False, fontsize=8.5)
ax.set_title(
    "2001 was a national industrial recession, so which states fell\n"
    "is not the same question as which states were treated",
    loc="left",
    fontsize=10,
)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(PATHS.figures / "donor_screening.png", dpi=200)
# fig

# %% [markdown]
# ## The panel, written once
#
# Both outcome series, the registered donor pool plus Washington, over the full
# study window. Every later notebook reads this file rather than rebuilding it,
# so there is one definition of the panel in the project.
#
# A third series rides along, and it is not an outcome. Commercial sector
# electricity is a candidate **routine adjustment** variable: notebook `02`
# uses it to test whether adjusting the baseline for general economic activity
# removes the drift a bare time trend suffers. Commercial load is the right
# shape for that job precisely because the smelters do not drive it. Industrial
# output would be the more obvious proxy and is the wrong one, because
# adjusting for it would adjust away the intervention.

# %%
activity = select_series(seds, ACTIVITY_PROXY_MSN)

both = []
for code, frame in (
    (OUTCOME_MSN, primary),
    (SECONDARY_OUTCOME_MSN, secondary),
    (ACTIVITY_PROXY_MSN, activity),
):
    part = balanced_panel(frame, units, years).assign(msn=code)
    both.append(part)
analysis_panel = pd.concat(both, ignore_index=True)[["msn", "state", "year", "value"]]

destination = PATHS.processed / "panel.parquet"
analysis_panel.to_parquet(destination, index=False)
print(f"wrote {len(analysis_panel):,} rows to {destination.relative_to(PATHS.root)}")
analysis_panel.groupby("msn").agg(
    units=("state", "nunique"), years=("year", "nunique"), rows=("value", "size")
)

# %% [markdown]
# ---
# ## Closing
#
# **Finding:** SEDS supports this study, with three caveats that have to be
# handled in code rather than remembered. Summing component codes inflates
# industrial energy three to five times and by a different factor per state,
# which is why `select_series` cannot aggregate. The choice between industrial
# electricity and total industrial energy changes the size of the 2001 event by
# roughly a factor of two, settled by the mechanism rather than by preference.
# And the file is a reconciled statistical estimate rather than a meter
# reading, which bounds how precise any claim built on it can honestly be.
#
# The donor pool decision came out more interesting than a clean confirmation.
# Only three of the ten excluded states moved sharply in 2001, while five
# states left in the pool fell by more than 10% and one of them fell further
# than Oregon. 2001 was a national industrial recession, so the states that
# fell are not the states that were treated, and screening donors on the
# outcome would manufacture whatever effect the analyst wanted. The registered
# mechanism-based rule looks worse against that table than an outcome-based one
# would, which is precisely why it is the one worth keeping.
#
# **Next:** `02_naive_baselines` builds the two things a practitioner would
# reach for first, a pre versus post difference and an ASHRAE Guideline 14
# regression baseline, and shows what each one cannot separate.
