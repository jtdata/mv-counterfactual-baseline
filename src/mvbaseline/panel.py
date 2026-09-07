"""Building the treated unit, the donor pool, and the study periods.

The donor pool is where this study can most easily fool itself, so the rule
lives in code with a test rather than in a notebook cell. The 2000 and 2001
Western energy crisis treated California, Oregon, Washington and Montana at
once, and the Oregon and Montana smelters curtailed in the same months as the
Washington ones. Those states are the nearest neighbours to Washington on any
pre-treatment distance, so an unrestricted optimiser weights them heavily,
absorbs the treatment into the counterfactual, and biases the estimated effect
toward zero.

`donor_pool` therefore excludes them by default, and takes the exclusion list
as an argument so `03_donor_pool` can fit both versions and report the
difference rather than assert it.
"""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd

from mvbaseline.config import (
    ANTICIPATION_YEARS,
    BASELINE_END,
    BASELINE_START,
    CONTAMINATED_DONORS,
    STRUCTURAL_EXCLUSIONS,
    TREATMENT_YEAR,
)


def donor_pool(
    series: pd.DataFrame,
    *,
    treated: str = "WA",
    exclude: Sequence[str] = CONTAMINATED_DONORS,
    structural: Sequence[str] = STRUCTURAL_EXCLUSIONS,
) -> list[str]:
    """Control states available to build the counterfactual.

    Args:
        series: output of `mvbaseline.seds.select_series`.
        treated: the treated unit, excluded from its own donor pool.
        exclude: states treated by the same shock. Pass an empty sequence to
            build the deliberately contaminated pool `03_donor_pool` compares
            against.
        structural: never-donors, such as the national aggregate.

    Returns:
        Sorted state codes, with no duplicates.
    """
    dropped = {treated, *exclude, *structural}
    return sorted(set(series["state"].unique()) - dropped)


def balanced_panel(series: pd.DataFrame, units: Sequence[str], years: range) -> pd.DataFrame:
    """Restrict to units and years with no gaps, failing loudly on a hole.

    Every counterfactual estimator here assumes a rectangular panel. A donor
    missing a year would otherwise be silently dropped or forward filled by
    whichever library saw it first.

    Raises:
        ValueError: a requested unit and year combination is missing.
    """
    want = pd.MultiIndex.from_product([sorted(units), list(years)], names=["state", "year"])
    have = series.set_index(["state", "year"])["value"]
    missing = want.difference(have.index)
    if len(missing) > 0:
        raise ValueError(f"panel is not balanced: {len(missing)} missing cells, e.g. {missing[:3]}")
    return have.reindex(want).reset_index()


def baseline_years(
    *,
    start: int = BASELINE_START,
    end: int = BASELINE_END,
    anticipation: Sequence[int] = ANTICIPATION_YEARS,
) -> list[int]:
    """Years used to fit the counterfactual, with anticipation years removed.

    Washington industrial electricity already fell 10.4% in 2000 as
    curtailment began, so 2000 is partially treated. Fitting the baseline
    through it drags the counterfactual down and understates avoided use.
    """
    return [y for y in range(start, end + 1) if y not in set(anticipation)]


def is_treated(year: int, *, treatment_year: int = TREATMENT_YEAR) -> bool:
    """Whether a year falls in the reporting period."""
    return year >= treatment_year
