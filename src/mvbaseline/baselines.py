"""Single-unit baselines: what an M&V practitioner reaches for first.

These are the methods notebook `02` shows failing, and the reference points
notebook `06` compares the panel estimators against. They use only the treated
unit's own history, which is the defining limitation: with no comparison group
there is nothing to net out a shock that hit everyone.

`trend_baseline` follows the shape of an ASHRAE Guideline 14 whole-facility
(IPMVP Option C) baseline. A real one regresses consumption on weather and
operating variables; this one has only a time trend, because state-level annual
industrial electricity has no monthly weather signal to regress on and the
predictor set is a decision deferred to notebook `05`. The fit statistics are
the ones Guideline 14 asks for, so the model can be judged on M&V's own terms.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

#: ASHRAE Guideline 14 baseline acceptance guidance for **monthly** data.
#: Quoted here as the benchmark an M&V reader recognises, not because it is the
#: right threshold for annual data, which Guideline 14 does not cover. Annual
#: models have far fewer points and far less within-year variation to explain,
#: so they clear a monthly CV(RMSE) bar easily. That is part of notebook `02`'s
#: argument rather than a reason to trust the number.
CV_RMSE_GUIDANCE_MONTHLY = 15.0
NMBE_GUIDANCE_MONTHLY = 5.0


@dataclass(frozen=True)
class BaselineResult:
    """One fitted baseline and the avoided energy use it implies.

    Attributes:
        cv_rmse: coefficient of variation of the root mean squared error over
            the baseline period, as a percentage. Lower is a tighter fit.
        nmbe: normalised mean bias error over the baseline period, as a
            percentage. Near zero by construction for an ordinary least
            squares fit with an intercept, so it is diagnostic only when the
            model is applied outside the data it was fitted on.
        avoided_absolute: projected baseline minus actual, summed over the
            reporting period, in the units of the input series.
        avoided_percent: the same quantity as a percentage of the projected
            baseline. Positive means less energy was used than the baseline
            projected.
        projected: the adjusted baseline over the reporting period.
        actual: observed consumption over the reporting period.
    """

    cv_rmse: float
    nmbe: float
    avoided_absolute: float
    avoided_percent: float
    projected: pd.Series
    actual: pd.Series

    def passes_monthly_guidance(self) -> bool:
        """Whether the baseline clears Guideline 14's monthly-data thresholds.

        Notebook `02` shows that clearing them is close to meaningless here:
        most untreated states clear them too, while the same procedure reports
        large fictitious avoided energy use for them.
        """
        return self.cv_rmse < CV_RMSE_GUIDANCE_MONTHLY and abs(self.nmbe) < NMBE_GUIDANCE_MONTHLY


def prepost_difference(
    series: pd.Series, pre_years: Sequence[int], post_years: Sequence[int]
) -> float:
    """Apparent avoided energy use from comparing period means, as a percentage.

    The simplest thing anyone does, and wrong for a reason worth naming: it
    charges every trend, cycle and unrelated shock in the gap between the two
    periods to the intervention.

    Returns:
        Positive means the reporting period averaged below the baseline period.
    """
    pre_mean = float(series.loc[list(pre_years)].mean())
    post_mean = float(series.loc[list(post_years)].mean())
    return (pre_mean - post_mean) / pre_mean * 100


def trend_baseline(
    series: pd.Series,
    pre_years: Sequence[int],
    post_years: Sequence[int],
    *,
    degree: int = 1,
) -> BaselineResult:
    """Fit a trend on the baseline period, project it, and price the gap.

    Args:
        series: consumption indexed by year.
        pre_years: baseline period. Need not be contiguous, so an anticipation
            year can be excluded (ADR-0002).
        post_years: reporting period.
        degree: polynomial order of the trend. 1 is a straight line, which is
            what a Guideline 14 baseline with a single time regressor amounts
            to.

    Returns:
        A `BaselineResult`. `avoided_percent` is positive when actual
        consumption fell below the projected baseline.

    Raises:
        ValueError: fewer baseline points than the fit needs.
    """
    pre_years, post_years = list(pre_years), list(post_years)
    n_params = degree + 1
    if len(pre_years) <= n_params:
        raise ValueError(f"need more than {n_params} baseline years, got {len(pre_years)}")

    x = np.asarray(pre_years, dtype=float)
    y = series.loc[pre_years].to_numpy(dtype=float)
    coefficients = np.polyfit(x, y, degree)
    fitted = np.polyval(coefficients, x)
    residuals = y - fitted

    denominator = len(y) - n_params
    cv_rmse = float(np.sqrt((residuals**2).sum() / denominator) / y.mean() * 100)
    nmbe = float(residuals.sum() / (denominator * y.mean()) * 100)

    projected = pd.Series(
        np.polyval(coefficients, np.asarray(post_years, dtype=float)),
        index=post_years,
        name="projected",
    )
    actual = series.loc[post_years].astype(float).rename("actual")
    avoided_absolute = float((projected - actual).sum())

    return BaselineResult(
        cv_rmse=cv_rmse,
        nmbe=nmbe,
        avoided_absolute=avoided_absolute,
        avoided_percent=avoided_absolute / float(projected.sum()) * 100,
        projected=projected,
        actual=actual,
    )
