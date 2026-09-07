"""Loading and reshaping the EIA State Energy Data System.

SEDS ships one row per (state, MSN) with a column per year. Every consumer of
this project's data goes through `load_seds`, which melts it to long form once
and caches to Parquet.

The one trap this module exists to prevent: SEDS MSN codes are a mixture of
published totals and their own components. Every code ending in `ICB` is
industrial-sector consumption in billion Btu, and `TEICB` is the published
total of the other 53. Summing all codes ending in `ICB` therefore
double counts by roughly a factor of four (verified at 4.17x for Washington in
2000: 2,276,201 against a published total of 546,496). `select_series` takes an
explicit MSN and never aggregates across codes, so the mistake is not
available.
"""

from __future__ import annotations

import logging

import pandas as pd

from mvbaseline.config import PATHS

logger = logging.getLogger(__name__)

RAW_CSV = PATHS.raw / "seds" / "use_all_btu.csv"
CACHE_PARQUET = PATHS.interim / "seds_long.parquet"

#: Codes that are published sector totals rather than components. Anything not
#: in here is a component of one of these and must not be summed with them.
SECTOR_TOTALS = {
    "TERCB": "Residential",
    "TECCB": "Commercial",
    "TEICB": "Industrial",
    "TEACB": "Transportation",
    "TETCB": "All sectors",
}


def load_seds(*, force_reload: bool = False) -> pd.DataFrame:
    """Load SEDS in long form, cached to Parquet.

    Returns:
        One row per (state, msn, year): `state`, `msn`, `year` (int),
        `value` (float, billion Btu). Rows with a non-numeric value are
        dropped and the count logged.

    Raises:
        FileNotFoundError: the source CSV has not been fetched yet.
    """
    if CACHE_PARQUET.exists() and not force_reload:
        return pd.read_parquet(CACHE_PARQUET)

    if not RAW_CSV.exists():
        raise FileNotFoundError(f"{RAW_CSV} not found. Run `mvbaseline fetch seds` first.")

    raw = pd.read_csv(RAW_CSV)
    long = raw.drop(columns=["Data_Status"]).melt(
        id_vars=["State", "MSN"], var_name="year", value_name="value"
    )
    long.columns = ["state", "msn", "year", "value"]
    long["year"] = long["year"].astype(int)
    long["value"] = pd.to_numeric(long["value"], errors="coerce")
    dropped = int(long["value"].isna().sum())
    if dropped:
        logger.info("dropped %d non-numeric SEDS values", dropped)
    long = long.dropna(subset=["value"]).reset_index(drop=True)

    PATHS.ensure()
    long.to_parquet(CACHE_PARQUET, index=False)
    return long


def select_series(seds: pd.DataFrame, msn: str) -> pd.DataFrame:
    """One MSN code, as a state by year panel. Never sums across codes.

    Args:
        seds: output of `load_seds`.
        msn: a single MSN code, e.g. `ESICB`.

    Returns:
        One row per (state, year): `state`, `year`, `value`.

    Raises:
        ValueError: `msn` is not present in the data.
    """
    if msn not in set(seds["msn"].unique()):
        raise ValueError(f"MSN {msn!r} not in SEDS")
    out = seds.loc[seds["msn"] == msn, ["state", "year", "value"]]
    return out.sort_values(["state", "year"]).reset_index(drop=True)
