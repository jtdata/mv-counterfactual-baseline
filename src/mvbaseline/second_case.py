"""Panel construction for the second case, Washington Initiative 937.

The first case has `mvbaseline.panel`. This is its counterpart, kept separate
rather than parameterised because the two designs differ in ways that would
turn shared helpers into a tangle of flags: different treatment year, a
three-year anticipation window instead of one, a donor exclusion resting on
policy adoption rather than geography, and a per-capita outcome.

Everything here reads its constants from `mvbaseline.config`, which records the
design registered in ADR-0007 before any estimate for this case existed.
"""

from __future__ import annotations

import pandas as pd

from mvbaseline.config import (
    EIA937_BASELINE_END,
    EIA937_BASELINE_START,
    EIA937_CONTAMINATED_DONORS,
    EIA937_REPORTING_END,
    EIA937_REPORTING_START,
    STRUCTURAL_EXCLUSIONS,
)


def baseline_years_937() -> list[int]:
    """The registered baseline, 1990 to 2006 inclusive.

    No year is withheld from inside it. The anticipation window sits after it
    and before the reporting period, so it is excluded by falling in neither.
    """
    return list(range(EIA937_BASELINE_START, EIA937_BASELINE_END + 1))


def reporting_years_937() -> list[int]:
    """The registered reporting period, 2010 to 2024 inclusive."""
    return list(range(EIA937_REPORTING_START, EIA937_REPORTING_END + 1))


def donor_pool_937(
    frame: pd.DataFrame,
    *,
    treated: str = "WA",
    exclude: tuple[str, ...] = EIA937_CONTAMINATED_DONORS,
    structural: tuple[str, ...] = STRUCTURAL_EXCLUSIONS,
) -> list[str]:
    """States permitted to build Washington's counterfactual for this case.

    The exclusion rule is different in kind from the first case's. There, the
    excluded states shared a regional shock and were Washington's nearest
    neighbours, so removing them cost similarity. Here they are excluded for
    having adopted a comparable policy, and the states that remain are
    concentrated in the South, the Plains and the interior West. The pool is
    cleaner on policy and dirtier on similarity, and ADR-0007 records that both
    cannot be had at once.

    Args:
        frame: any frame with a `state` column, or a year by state matrix.
        treated: the treated unit, never its own donor.
        exclude: states treated by a comparable intervention.
        structural: never-donors, such as the national aggregate.

    Returns:
        Permitted donor codes, sorted, so the pool is stable across runs.
    """
    units = set(frame["state"].unique()) if "state" in frame.columns else set(frame.columns)
    forbidden = {treated, *exclude, *structural}
    return sorted(units - forbidden)


def per_capita(numerator: pd.DataFrame, denominator: pd.DataFrame) -> pd.DataFrame:
    """Divide a year by state matrix by population, aligned on both axes.

    Washington's population grew faster than most of the permitted donors over
    this period, so comparing levels would charge population divergence to the
    policy. Dividing first makes the comparison one the donors can support.

    Args:
        numerator: year by state consumption.
        denominator: year by state population, covering at least the same
            years and states.

    Returns:
        Year by state consumption per head, with the numerator's column order.

    Raises:
        ValueError: the denominator is missing a required year or state, or
            contains a non-positive value where one is needed.
    """
    missing_states = [c for c in numerator.columns if c not in denominator.columns]
    missing_years = [y for y in numerator.index if y not in denominator.index]
    if missing_states or missing_years:
        raise ValueError(f"population is missing states {missing_states} and years {missing_years}")
    aligned = denominator.loc[numerator.index, numerator.columns]
    if (aligned <= 0).to_numpy().any():
        bad = aligned.columns[(aligned <= 0).any()].tolist()
        raise ValueError(f"population is non-positive for {bad}, cannot divide")
    return numerator / aligned
