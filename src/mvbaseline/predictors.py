"""Build the pre-registered predictor matrix for the synthetic control.

Notebook `03` matched on the pre-treatment outcome path alone, with every
baseline year weighted equally. That is a defensible simplification when the
outcome history is long, and it was stated as one. It also leaves the whole
burden of identification on a single series.

Abadie, Diamond and Hainmueller (2010) match on a vector of predictors instead,
with a second set of weights `V` deciding how much each predictor matters.
This module assembles that vector from the registered SEDS extract and
nothing else, so the predictor set introduces no new data source. What goes in
it is fixed in `mvbaseline.config` and recorded in ADR-0005.

Two rules govern what may be a predictor here, and both matter:

1. **It must be observable over the baseline period.** Real state GDP is the
   predictor an economist would reach for first, and SEDS carries it only from
   1997. Two years of a thirty-year baseline is not a covariate.
2. **It must not be a consequence of the treatment.** Every entry is averaged
   over the baseline period only, so nothing from 2000 onward can leak in.
   Industrial output would fail this test even measured before treatment, for
   the reason notebook `02` gave: adjusting for it adjusts away the
   intervention.
"""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd

from mvbaseline.config import OUTCOME_LAG_WINDOWS, OUTCOME_MSN, PREDICTOR_SPEC
from mvbaseline.seds import select_series


def _series_matrix(seds: pd.DataFrame, msn: str) -> pd.DataFrame:
    return select_series(seds, msn).pivot_table(index="year", columns="state", values="value")


def build_predictors(
    seds: pd.DataFrame,
    units: Sequence[str],
    pre_years: Sequence[int],
    *,
    outcome_msn: str = OUTCOME_MSN,
    spec: Sequence[tuple[str, str, str | None]] = PREDICTOR_SPEC,
    lag_windows: Sequence[tuple[int, int]] = OUTCOME_LAG_WINDOWS,
) -> pd.DataFrame:
    """Assemble the predictor matrix, one row per predictor and one column per unit.

    Args:
        seds: output of `mvbaseline.seds.load_seds`.
        units: the treated unit and its donors, in any order.
        pre_years: baseline period. Every predictor is a baseline-period mean,
            so no reporting-period information can enter.
        outcome_msn: the outcome, whose sub-period means enter as lags.
        spec: `(name, numerator MSN, denominator MSN or None)` entries.
        lag_windows: inclusive `(start, end)` baseline sub-periods whose
            outcome means become predictors.

    Returns:
        A frame indexed by predictor name with one column per unit. Ratios are
        computed on baseline-period totals rather than as a mean of annual
        ratios, so a single small-denominator year cannot dominate.

    Raises:
        ValueError: a unit is missing from a required series, a lag window
            falls outside `pre_years`, or a denominator is zero.
    """
    units = list(units)
    pre_years = list(pre_years)
    rows: dict[str, pd.Series] = {}

    outcome = _series_matrix(seds, outcome_msn)
    for start, end in lag_windows:
        window = [y for y in pre_years if start <= y <= end]
        if not window:
            raise ValueError(f"lag window {start}-{end} has no years inside the baseline period")
        rows[f"outcome_mean_{start}_{end}"] = outcome.loc[window, units].mean()

    for name, numerator_msn, denominator_msn in spec:
        numerator = _series_matrix(seds, numerator_msn)
        missing = [unit for unit in units if unit not in numerator.columns]
        if missing:
            raise ValueError(f"{numerator_msn} is missing units: {missing}")
        if denominator_msn is None:
            rows[name] = numerator.loc[pre_years, units].mean()
            continue
        denominator = _series_matrix(seds, denominator_msn)
        totals = denominator.loc[pre_years, units].sum()
        if (totals <= 0).any():
            zeros = list(totals.index[totals <= 0])
            raise ValueError(f"{denominator_msn} sums to zero over the baseline for {zeros}")
        rows[name] = numerator.loc[pre_years, units].sum() / totals

    frame = pd.DataFrame(rows).T
    frame.index.name = "predictor"
    frame.columns.name = "state"
    if frame.isna().to_numpy().any():
        bad = frame.columns[frame.isna().any()].tolist()
        raise ValueError(f"predictor matrix has missing values for {bad}")
    return frame.loc[:, units]


def standardise(predictors: pd.DataFrame) -> pd.DataFrame:
    """Rescale each predictor to unit standard deviation across units.

    Without this the predictor weights `V` are not comparable: population is
    in thousands of people and a fuel share is a fraction, so an unstandardised
    optimiser would spend its whole budget on whichever predictor happens to
    have the largest numbers. Abadie's implementation standardises for the same
    reason.

    A predictor with no variation across units carries no information for
    matching and is dropped rather than divided by zero.
    """
    spread = predictors.std(axis=1, ddof=0)
    keep = spread > 0
    return predictors.loc[keep].div(spread[keep], axis=0)
