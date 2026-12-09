"""Single owner of every path and constant in the project.

Nothing else in the codebase constructs a path or hardcodes a date. The study
design constants below are the ones ADR-0002, ADR-0003 and ADR-0004 fix before
any modelling runs, so that the donor pool and the treatment date cannot be
quietly tuned to improve a result.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# Repository root, resolved from this file's location so it works from a
# notebook, a test, or a script without any sys.path manipulation.
ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Paths:
    root: Path = ROOT
    raw: Path = ROOT / "data" / "raw"
    interim: Path = ROOT / "data" / "interim"
    processed: Path = ROOT / "data" / "processed"
    figures: Path = ROOT / "reports" / "figures"
    reports: Path = ROOT / "reports"

    def ensure(self) -> None:
        """Create the writable directories. Never touches data/raw contents."""
        for p in (self.raw, self.interim, self.processed, self.figures):
            p.mkdir(parents=True, exist_ok=True)


PATHS = Paths()

# One seed for the whole project. Every stochastic call takes it explicitly.
SEED = 20260907

# --- Study design, fixed in advance -----------------------------------------
# These are pre-registered in ADRs. Changing one is a decision that gets
# recorded, not a parameter that gets swept until the answer improves.

#: First treated year. Kaiser announced the Mead curtailment in December 2000
#: and the smelter was down from January 2001; by that summer every regional
#: smelter was shut or intermittent. See ADR-0002.
TREATMENT_YEAR = 2001

#: Excluded from the baseline period as partially treated. Washington
#: industrial electricity already fell 10.4% in 2000 as curtailment began, so
#: leaving it in the baseline drags the counterfactual down and understates
#: the effect. See ADR-0002.
ANTICIPATION_YEARS = (2000,)

#: Baseline (pre-treatment) period used to fit every counterfactual.
BASELINE_START = 1970
BASELINE_END = 1999

#: Reporting period over which avoided energy use is accumulated.
REPORTING_START = 2001
REPORTING_END = 2010

#: States excluded from the donor pool because they were themselves treated by
#: the same shock, which violates the no-interference assumption. Primary
#: aluminum smelters in the Bonneville service area plus the states inside the
#: Western energy crisis. See ADR-0003.
CONTAMINATED_DONORS = ("OR", "MT", "ID", "CA", "NV", "AZ", "UT", "WY", "NM", "CO")

#: Never donors: the treated unit, the national aggregate, and the district.
STRUCTURAL_EXCLUSIONS = ("WA", "US", "DC")

#: Primary outcome. SEDS code for electricity consumed by the industrial
#: sector, billion Btu. Aluminum smelting is an electricity process, and this
#: series falls 45.4% in 2001, the largest single-year move in the whole
#: 1960 to 2022 record. See ADR-0004.
OUTCOME_MSN = "ESICB"

#: Secondary outcome, carried alongside so the headline is not an artefact of
#: one series choice. Total industrial energy, all fuels.
SECONDARY_OUTCOME_MSN = "TEICB"

#: Candidate routine-adjustment variable: commercial sector electricity. Not an
#: outcome. It is carried in the panel so notebook `02` can test whether
#: adjusting the baseline for general economic activity removes the drift that
#: a bare time trend suffers. Commercial load is chosen because the smelters do
#: not drive it, which is the property a routine adjustment needs and which
#: total industrial output would not have: adjusting for industrial output
#: would adjust away the intervention itself.
ACTIVITY_PROXY_MSN = "ESCCB"


#: Pre-registered predictor set for the synthetic control in notebook `05`.
#:
#: Each entry is `(name, numerator MSN, denominator MSN or None)`. A `None`
#: denominator means the series enters as a level; otherwise the ratio enters,
#: which is how structure rather than size gets matched.
#:
#: Every code here comes from the registered SEDS extract, so the predictor set
#: adds no new data source and no new retrieval date. Real state GDP would be
#: the natural economic predictor and is deliberately absent: SEDS carries it
#: only from 1997, which is two years of a thirty-year baseline. See ADR-0005
#: for what that costs and why splicing an earlier vintage was rejected.
PREDICTOR_SPEC = (
    ("population", "TPOPP", None),
    ("commercial_electricity", "ESCCB", None),
    ("industrial_share_of_total_energy", "TEICB", "TETCB"),
    ("electric_share_of_industrial_energy", "ESICB", "TEICB"),
    ("gas_share_of_industrial_energy", "NGICB", "TEICB"),
    ("petroleum_share_of_industrial_energy", "PAICB", "TEICB"),
    ("coal_share_of_industrial_energy", "CLICB", "TEICB"),
)

#: Baseline sub-periods whose outcome means enter the predictor set alongside
#: `PREDICTOR_SPEC`. Abadie, Diamond and Hainmueller match on several lags of
#: the outcome rather than one pooled mean, so that the counterfactual has to
#: reproduce the shape of the baseline and not merely its average. Three
#: decades, split at decade boundaries. See ADR-0005.
OUTCOME_LAG_WINDOWS = ((1970, 1979), (1980, 1989), (1990, 1999))


# ---------------------------------------------------------------------------
# The second case: Washington Initiative 937, the Energy Independence Act.
# Registered in ADR-0007 before any estimate for this case existed. The test
# statistic is registered separately in ADR-0006.
# ---------------------------------------------------------------------------

#: Year the conservation acquisition targets first bind. Not 2012, which is the
#: first *renewable* milestone and would place two treated years in the
#: baseline. See ADR-0007.
EIA937_TREATMENT_YEAR = 2010

#: Passed November 2006; utilities spent these years identifying and in many
#: cases acquiring conservation early. Neither cleanly treated nor cleanly
#: untreated, so they enter neither period.
EIA937_ANTICIPATION_YEARS = (2007, 2008, 2009)

EIA937_BASELINE_START = 1990
EIA937_BASELINE_END = 2006
EIA937_REPORTING_START = 2010
EIA937_REPORTING_END = 2024

#: States with an energy efficiency resource standard at any point in the
#: reporting period, so treated by a comparable intervention. Source: ACEEE's
#: state EERS database. Later adopters (OR 2016, NH and NJ 2018, VA 2020) are
#: excluded too: a donor treated part way through a fifteen-year window is
#: worse than one treated throughout, because the contamination is invisible in
#: any single summary.
EIA937_CONTAMINATED_DONORS = (
    "AK",
    "AZ",
    "AR",
    "CA",
    "CO",
    "CT",
    "DE",
    "HI",
    "IL",
    "MD",
    "MA",
    "ME",
    "MI",
    "MN",
    "NV",
    "NH",
    "NJ",
    "NM",
    "NY",
    "NC",
    "OR",
    "PA",
    "RI",
    "TX",
    "VT",
    "VA",
    "WI",
)

#: Primary outcome: residential electricity per capita. Total electricity was
#: rejected because Washington's industrial series is still recovering from the
#: first case's treatment throughout this baseline.
EIA937_OUTCOME_MSN = "ESRCB"
EIA937_SECONDARY_OUTCOME_MSN = "ESCCB"

#: Denominator for both outcomes. Washington's population grew faster than most
#: donors, so a level comparison would charge population divergence to the
#: policy.
EIA937_PER_CAPITA_MSN = "TPOPP"

# --------------------------------------------------------------------------
# The utility-level design for Initiative 937 (ADR-0009). Frozen by the stage-2
# amendment from design-stage fields only, before any sales figure was read.
# `mvbaseline.eia861.design_stage_selection` reproduces these lists from the
# raw files; notebook `08` asserts that it still does.
# --------------------------------------------------------------------------

#: RCW 19.285.030: a qualifying utility serves more than this many customers.
EIA937_QUALIFYING_THRESHOLD = 25_000

#: Utilities with fewer Washington customers than this in 2006 are excluded,
#: added in the stage-2 amendment: a unit that mostly serves another state is
#: not a Washington comparison.
EIA937_MINIMUM_CUSTOMERS = 1_000

#: Earliest year from 1990 to 1997 with at least five complete comparison
#: utilities. It is 1990, so the baseline is the same as ADR-0007's.
EIA937_UTILITY_BASELINE_START = 1990

#: Treated: more than 25,000 Washington customers in 2006, complete data, no
#: imputed reporting year, not in a mergers file. EIA utility numbers.
EIA937_UTILITY_TREATED = (
    1579,  # PUD No 1 of Benton County
    3413,  # PUD No 1 of Chelan County
    3644,  # PUD No 1 of Clallam County
    3660,  # PUD No 1 of Clark County
    4442,  # PUD No 1 of Cowlitz County
    7548,  # PUD No 1 of Grays Harbor County
    8699,  # Inland Power & Light Company
    10944,  # PUD No 1 of Lewis County
    14354,  # PacifiCorp
    14624,  # PUD No 2 of Grant County
    14668,  # Peninsula Light Company
    15419,  # PUD No 3 of Mason County
    15500,  # Puget Sound Energy
    16868,  # City of Seattle
    17470,  # PUD No 1 of Snohomish County
    18429,  # City of Tacoma
)

#: Comparison: 1,000 to 25,000 Washington customers in 2006 and at or under
#: 25,000 every year to 2024, complete data, no imputed reporting year, not in
#: a mergers file.
EIA937_UTILITY_COMPARISON = (
    1625,  # Benton Rural Electric Assn
    1723,  # Big Bend Electric Coop
    3295,  # City of Centralia
    4041,  # Columbia Rural Elec Assn
    5326,  # PUD No 1 of Douglas County
    5832,  # Elmhurst Mutual Power & Light Co
    6149,  # City of Ellensburg
    10393,  # PUD No 1 of Klickitat County
    10627,  # Lakeview Light & Power
    12744,  # Modern Electric Water Company
    14055,  # PUD No 1 of Okanogan County
    14324,  # PUD No 2 of Pacific County
    14653,  # PUD No 1 of Pend Oreille County
    15231,  # City of Port Angeles
    19784,  # Vera Irrigation District #15
)

#: Primary outcome: residential sales per residential customer, in logs. The
#: short-form fallback in ADR-0009 was not needed.
EIA937_UTILITY_OUTCOME = "residential sales per residential customer"
EIA937_UTILITY_SECONDARY_OUTCOME = "commercial sales per commercial customer"
