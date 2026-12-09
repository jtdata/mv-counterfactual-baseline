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
# # 00 Problem definition
#
# **Question this notebook answers:** What are we measuring, over what periods,
# and against what baseline?
#
# **Consumes:** `data/raw/seds/use_all_btu.csv`, fetched by
# `uv run mvbaseline fetch seds`.
#
# **Produces:** The study period diagram in `reports/figures/study_periods.png`,
# the outcome series chart, the motivating spillover chart, and the constants
# that every later notebook imports from `mvbaseline.config`.
#
# **Runtime:** Under a minute.
#
# ---
#
# This is a counterfactual estimation study, not a forecasting one. The
# distinction matters, because it determines what counts as a correct answer.
# A forecast is judged against what happened. A counterfactual estimate is
# judged against what *would have* happened, which is never observed.
# Everything difficult about this project follows from that.
#
# It uses the measurement and verification (M&V) frame, but it is not M&V of the
# usual kind. The unit is a state economy rather than a building, the data is
# annual, the intervention is a curtailment rather than an efficiency measure,
# and the counterfactual comes from other states rather than from Washington's
# own history. The next section says where the frame fits and where it does not.
#
# Four things have to be settled before any estimate is produced, and each has
# a plausible wrong answer:
#
# 1. **What is the intervention, and when?** Not "when did the number move",
#    which is circular, but what happened and on what date.
# 2. **What is the baseline period?** The stretch used to characterise
#    behaviour before the intervention, and critically, which years are
#    contaminated by early effects and must be left out.
# 3. **What is the outcome?** Energy in what form, for which sector. The wrong
#    series dilutes the effect or invents one.
# 4. **What builds the counterfactual?** For a single treated unit, the
#    comparison group is the entire identifying assumption.
#
# All four are fixed in `mvbaseline.config` and recorded in ADR-0002 through
# ADR-0004, before this notebook ran. That ordering is the point. A comparison
# group chosen after seeing the estimate is not a comparison group.

# %% [markdown]
# ## The M&V frame
#
# The International Performance Measurement and Verification Protocol (IPMVP)
# defines four measurement options. Option A and Option B isolate a retrofit
# and meter it directly. Option D calibrates a simulation. **Option C uses
# whole-facility data, typically the utility bill.**
#
# This study borrows Option C's logic at economy scale. The state stands in for
# the facility, the EIA State Energy Data System for the utility bill, and the
# counterfactual for the adjusted baseline. The core IPMVP equation is:
#
# > savings = (baseline period energy `-` reporting period energy)
# > `±` routine adjustments `±` non-routine adjustments
#
# **Routine adjustments** handle things expected to vary, principally weather.
# **Non-routine adjustments** handle changes in static factors: floor area,
# occupancy, production level, equipment inventory. A smelter closing is the
# textbook non-routine event, the kind of thing M&V normally treats as a
# nuisance to correct away.
#
# Here it is the treatment. The whole study is an attempt to measure a
# non-routine adjustment properly, which is the case standard M&V handles least
# well and where causal inference has something real to offer.
#
# Two terms that get used interchangeably and should not be. **Avoided energy
# use** is measured against the baseline adjusted to reporting period
# conditions, and answers "how much did we not consume". **Normalised savings**
# adjusts both periods to a fixed reference condition, and answers "how much
# better is this building". This study estimates avoided energy use.
#
# ### Where the analogy stops
#
# The frame is useful, but it is stretched in five places, and each one changes
# how the result should be read.
#
# - **No measurement boundary.** A state's industrial sector has no boundary to
#   draw, so anything else that changed in it is inside the estimate.
# - **A curtailment, not an efficiency measure.** The smelters stopped
#   producing. The avoided energy is lost output, not the same work done with
#   less energy. The nearest real M&V analogue is settling a load curtailment
#   or demand response payment, and BPA's buyback contracts were close to that.
# - **Annual data.** Guideline 14's acceptance thresholds were written for
#   monthly and hourly building models. Notebook `02` applies them to 30
#   annual points in order to test them, not to rely on them.
# - **No weather adjustment.** Smelting load does not respond to weather
#   (ADR-0005), so the comparison group does the job that routine adjustment
#   usually does.
# - **A comparison-group counterfactual.** Option C usually projects the
#   unit's own baseline forward. Here the baseline is built from donor states,
#   which is a programme impact evaluation design. With one treated unit,
#   inference comes from placebo permutation, not standard errors.
#
# The accurate label is a policy-scale impact evaluation that uses M&V's
# counterfactual logic and vocabulary. The failures it documents, fit
# statistics that pass while the estimate is biased and design choices nobody
# records, are the same ones that affect building-scale M&V.

# %%
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import pandas as pd

from mvbaseline.config import (
    ANTICIPATION_YEARS,
    BASELINE_END,
    BASELINE_START,
    CONTAMINATED_DONORS,
    OUTCOME_MSN,
    PATHS,
    REPORTING_END,
    REPORTING_START,
    SECONDARY_OUTCOME_MSN,
    TREATMENT_YEAR,
)
from mvbaseline.panel import baseline_years, donor_pool
from mvbaseline.plotting import PALETTE, set_style
from mvbaseline.seds import load_seds, select_series

PATHS.ensure()
set_style()

seds = load_seds()
print(
    f"{len(seds):,} rows, {seds['state'].nunique()} states, "
    f"{seds['msn'].nunique()} MSN codes, {seds['year'].min()} to {seds['year'].max()}"
)

# %% [markdown]
# ## The intervention
#
# In December 2000 Kaiser Aluminum announced it would idle its Mead smelter
# near Spokane and resell the Bonneville Power Administration electricity it
# would have used, expecting about $52 million. Mead was down from January
# 2001. By that summer all ten Pacific Northwest primary aluminum smelters were
# shut or running intermittently, and BPA had cut supply to smelters to roughly
# 40% of their demand, about 1,425 average megawatts out of a regional load
# near 3,150 average megawatts.
#
# The trigger was the Western energy crisis, which drove wholesale prices
# sharply higher through the second half of 2000. The mechanism, though, was
# administrative: BPA's rate case reducing the industrial allocation, its
# buyback of power from smelters, and the five year contracts effective
# 1 October 2001. A federal power marketing agency paid industrial customers
# not to consume. That is a datable intervention with a policy instrument
# behind it, which is what makes this an M&V question rather than a story about
# commodity prices.
#
# The figures in this section are historical record, cited rather than
# computed: the megawatt figures from the Northwest Power and Conservation
# Council's [aluminum industry history](https://www.nwcouncil.org/history/Aluminum/),
# the timing of the price rise from FERC's
# [chronology of the crisis](https://www.ferc.gov/sites/default/files/2020-05/chronology-glance.pdf),
# and the Kaiser announcement from
# [UPI, 10 December 2000](https://www.upi.com/Archives/2000/12/10/Kaiser-to-idle-smelter-and-sell-its-high-priced-electricity/5025976424400/).

# %% [markdown]
# ## Which year is actually the break?
#
# An earlier exploratory pass at this data used 1999 as the treatment year, on
# the recollection that a smelter had closed then. Before building anything on
# that, check it. The cell below ranks every single-year change in the outcome
# series across the full record, so the treatment date is chosen against the
# data and the historical record together rather than from memory.

# %%
outcome = select_series(seds, OUTCOME_MSN)
wa = outcome[outcome["state"] == "WA"].set_index("year")["value"].sort_index()

changes = wa.pct_change().dropna().mul(100).round(1)
ranked = changes.sort_values().head(5).rename("percent change").to_frame()
ranked.index.name = "year"
print(f"Largest single-year falls in WA {OUTCOME_MSN}, {wa.index.min()} to {wa.index.max()}:")
ranked

# %% [markdown]
# The largest fall in the entire record is 2001, and it is more than twice the
# size of the next one. The cell below shows the years around both candidate
# dates so the contrast is explicit.

# %%
window = pd.DataFrame(
    {
        "billion Btu": wa.loc[1998:2003].round(0).astype(int),
        "percent change": changes.loc[1998:2003],
    }
)
window.index.name = "year"
window

# %% [markdown]
# 1999 is a **5% increase**. There is nothing to explain there. The break is
# 2001, and 2000 is already partly down because curtailment was under way
# during that year.
#
# That partial year is why `ANTICIPATION_YEARS` exists. Fitting a baseline
# through a year that is already partially treated drags the counterfactual
# downward and understates avoided energy use. It is the more dangerous
# direction of error, because the result looks conservative while being wrong.
# 2000 is therefore dropped from the baseline rather than assigned to either
# period. See ADR-0002.

# %% [markdown]
# ## The study periods
#
# Three spans, fixed in `config.py`. The baseline period characterises normal
# behaviour, the anticipation year is discarded, and the reporting period is
# where avoided energy use accumulates.

# %%
years = baseline_years()
print(f"baseline period:    {BASELINE_START} to {BASELINE_END}, {len(years)} years used")
print(f"anticipation, dropped: {', '.join(str(y) for y in ANTICIPATION_YEARS)}")
print(f"treatment year:     {TREATMENT_YEAR}")
print(f"reporting period:   {REPORTING_START} to {REPORTING_END}")
print(f"primary outcome:    {OUTCOME_MSN} (industrial electricity, billion Btu)")
print(f"secondary outcome:  {SECONDARY_OUTCOME_MSN} (total industrial energy)")

# %%
fig, ax = plt.subplots(figsize=(10, 2.4))

# The anticipation band is one year wide, so its label is far wider than the
# band and would sit under the treatment marker. It is raised to its own row
# with a leader line instead, and the marker is clipped to the bar band so it
# cannot strike through any label.
spans = [
    ("baseline period", BASELINE_START, BASELINE_END + 1, PALETTE["baseline"], 0.27),
    ("2000 dropped", min(ANTICIPATION_YEARS), max(ANTICIPATION_YEARS) + 1, PALETTE["donor"], 0.52),
    ("reporting period", REPORTING_START, REPORTING_END + 1, PALETTE["reporting"], 0.27),
]
for label, x0, x1, colour, label_y in spans:
    ax.barh(0, x1 - x0, left=x0, height=0.42, color=colour, edgecolor="none")
    mid = (x0 + x1) / 2
    ax.text(mid, label_y, label, ha="center", va="bottom", fontsize=9)
    if label_y > 0.3:
        ax.plot([mid, mid], [0.22, label_y - 0.02], color=PALETTE["neutral"], lw=0.7)

ax.axvline(TREATMENT_YEAR, color=PALETTE["treated"], lw=1.6, ymin=0.388, ymax=0.642)
ax.text(
    TREATMENT_YEAR,
    -0.30,
    f"{TREATMENT_YEAR}\nsmelters idle",
    ha="center",
    va="top",
    fontsize=9,
    color=PALETTE["treated"],
)

ax.set_ylim(-0.85, 0.8)
ax.set_xlim(BASELINE_START - 2, REPORTING_END + 3)
ax.set_yticks([])
ax.set_xlabel("year")
ax.set_title(
    "The baseline is fitted without 2000, which is already partly treated",
    loc="left",
    pad=14,
)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(PATHS.figures / "study_periods.png", dpi=200)
# fig

# %% [markdown]
# ## The outcome series
#
# The same three spans over the actual data. This is the quantity the rest of
# the project estimates a counterfactual for.

# %%
fig, ax = plt.subplots(figsize=(10, 4.6))

ax.axvspan(BASELINE_START, BASELINE_END, color=PALETTE["baseline"], zorder=0)
ax.axvspan(REPORTING_START, REPORTING_END, color=PALETTE["reporting"], zorder=0)
ax.plot(wa.index, wa.to_numpy(), color=PALETTE["treated"], lw=1.8)
ax.axvline(TREATMENT_YEAR, color=PALETTE["reference_line"], lw=1, ls="--")

drop = changes.loc[TREATMENT_YEAR]
ax.annotate(
    f"{TREATMENT_YEAR}: {drop:.1f}%",
    xy=(TREATMENT_YEAR, wa.loc[TREATMENT_YEAR]),
    xytext=(TREATMENT_YEAR + 6, wa.loc[TREATMENT_YEAR] * 1.5),
    fontsize=9,
    color=PALETTE["treated"],
    arrowprops={"arrowstyle": "->", "color": PALETTE["treated"], "lw": 1},
)

handles = [
    mpatches.Patch(color=PALETTE["baseline"], label="baseline period"),
    mpatches.Patch(color=PALETTE["reporting"], label="reporting period"),
]
ax.legend(handles=handles, frameon=False, fontsize=9, loc="upper left")
ax.set_xlabel("year")
ax.set_ylabel(f"industrial electricity, billion Btu ({OUTCOME_MSN})")
ax.set_title(
    f"Washington industrial electricity falls {abs(drop):.0f}% in one year, "
    "the largest move on record",
    loc="left",
)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(PATHS.figures / "outcome_series.png", dpi=200)
# fig

# %% [markdown]
# ## The estimand, in words before any code
#
# > **Avoided industrial electricity use in Washington, summed over
# > 2001 to 2010, measured as the difference between the observed series and an
# > adjusted baseline built from states that were not themselves affected by
# > the 2000 and 2001 Western energy crisis.**
#
# Two things that sentence rules out, deliberately.
#
# It is not "the effect of the energy crisis on Washington". The crisis is the
# cause of the intervention, not the intervention. Asking about the crisis
# would make every Western state treated and leave nothing to compare against.
#
# It is not "the effect of aluminum smelting leaving Washington". Some of that
# load might have returned, moved to another sector, or been replaced by other
# industrial growth. The estimand is the net change in the sector's
# electricity, which is what a utility or a regulator would actually see on
# the meter.
#
# **What would falsify it.** If the donor states show a comparable fall in
# 2001 without a smelter curtailment, the design is measuring the recession or
# the crisis rather than the intervention, and the study fails. Notebook `03`
# tests exactly that, and the next cell is the reason to expect trouble.

# %% [markdown]
# ## Why this is harder than it looks
#
# The obvious comparison states are Oregon and Montana. They border
# Washington, share the Bonneville service area, and have similar industrial
# structure. Any algorithm that minimises pre-treatment distance will reach for
# them first.
#
# They also had aluminum smelters that curtailed in the same months, for the
# same reason, under the same BPA contracts. The chart below indexes each state
# to its own 2000 value, so the lines start together and the divergence after
# 2001 is directly readable.

# %%
teaser_states = ["WA", "OR", "MT", "TX", "OH", "GA"]
teaser = outcome[outcome["state"].isin(teaser_states)]
wide = teaser.pivot_table(index="year", columns="state", values="value").loc[1995:2008]
indexed = wide.div(wide.loc[2000]).mul(100)

# Within each group the states must stay distinguishable, so the two treated
# neighbours differ by dash pattern rather than sharing one colour. The clean
# donors are deliberately recessive and share a single legend entry, since the
# point is the group's behaviour, not any one of them.
treated_styles = {"OR": "-", "MT": "--"}

fig, ax = plt.subplots(figsize=(9.5, 4.8))
clean_labelled = False
for state in teaser_states:
    if state == "WA":
        ax.plot(
            indexed.index, indexed[state], color=PALETTE["treated"], lw=2.6, label="WA (treated)"
        )
    elif state in CONTAMINATED_DONORS:
        ax.plot(
            indexed.index,
            indexed[state],
            color=PALETTE["emphasis"],
            lw=1.8,
            ls=treated_styles.get(state, "-"),
            label=f"{state} (also treated)",
        )
    else:
        ax.plot(
            indexed.index,
            indexed[state],
            color=PALETTE["donor"],
            lw=1.4,
            label=None if clean_labelled else "clean donors (TX, OH, GA)",
        )
        clean_labelled = True

ax.axvline(TREATMENT_YEAR, color=PALETTE["reference_line"], lw=1, ls="--")
ax.axhline(100, color=PALETTE["reference_line"], lw=0.6, alpha=0.4)
ax.set_xlabel("year")
ax.set_ylabel("industrial electricity, indexed to 2000 = 100")
ax.set_title(
    "The nearest neighbours fell too, so they cannot build the counterfactual",
    loc="left",
)
ax.legend(frameon=False, fontsize=8, ncol=2)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(PATHS.figures / "spillover_motivation.png", dpi=200)
# fig

# %% [markdown]
# Oregon and Montana drop alongside Washington. A synthetic control that is
# free to use them will reproduce Washington's post-2001 path rather well,
# report a small effect, and show an excellent pre-treatment fit while doing
# it. Good fit is what makes it dangerous.
#
# In causal inference this is a violation of the no-interference assumption.
# In programme evaluation the same failure is called spillover, and it is why
# net-to-gross ratios exist. They are the same problem in two vocabularies,
# and this project uses both on purpose.
#
# The donor pool below is fixed in ADR-0003, before any estimate existed.

# %%
clean = donor_pool(outcome)
contaminated = donor_pool(outcome, exclude=())
print(f"donor pool as specified:   {len(clean)} states")
print(f"if nothing were excluded:  {len(contaminated)} states")
print(f"excluded for interference: {', '.join(CONTAMINATED_DONORS)}")

# %% [markdown]
# ---
# ## Closing
#
# **Finding:** The problem is defined. Estimate avoided industrial electricity
# use in Washington over 2001 to 2010, against a baseline fitted on 1970 to
# 1999 excluding 2000, using donor states outside the Western Interconnection.
# The remembered treatment date of 1999 does not survive contact with the data,
# which shows a 5% increase that year and the record's largest fall in 2001.
#
# In M&V terms it borrows IPMVP Option C's logic with a non-routine adjustment
# as the treatment, and the quantity is avoided energy use rather than
# normalised savings. It is not building-scale M&V: the unit is a state, the
# data is annual, the intervention is a curtailment, and the counterfactual
# comes from a comparison group of other states.
#
# **Next:** `01_data_and_traps` builds the panel and works through what SEDS
# gets wrong if read carelessly, including an aggregation error that inflates
# Washington's industrial energy by a factor of four and which invalidated the
# earlier attempt at this analysis.
