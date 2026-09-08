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
