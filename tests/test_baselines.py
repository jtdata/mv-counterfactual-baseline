"""The single-unit baselines, checked against series with known answers."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mvbaseline.baselines import (
    CV_RMSE_GUIDANCE_MONTHLY,
    BaselineResult,
    prepost_difference,
    trend_baseline,
)

PRE = list(range(1970, 2000))
POST = list(range(2001, 2011))


def flat(value: float = 100.0) -> pd.Series:
    years = PRE + POST
    return pd.Series([value] * len(years), index=years, dtype=float)


def straight_line(intercept: float, slope: float) -> pd.Series:
    years = PRE + POST
    return pd.Series([intercept + slope * (y - 1970) for y in years], index=years, dtype=float)


def test_a_perfectly_flat_series_has_no_savings():
    result = trend_baseline(flat(), PRE, POST)
    assert result.avoided_percent == pytest.approx(0.0, abs=1e-9)
    assert result.cv_rmse == pytest.approx(0.0, abs=1e-9)


def test_a_perfect_trend_is_extrapolated_with_no_savings():
    """If the trend continues, the baseline projects it and finds nothing."""
    result = trend_baseline(straight_line(100.0, 2.0), PRE, POST)
    assert result.avoided_percent == pytest.approx(0.0, abs=1e-8)
    assert result.cv_rmse == pytest.approx(0.0, abs=1e-8)


def test_a_drop_after_the_baseline_is_reported_as_savings():
    series = straight_line(100.0, 2.0)
    series.loc[POST] = series.loc[POST] * 0.5
    result = trend_baseline(series, PRE, POST)
    assert result.avoided_percent == pytest.approx(50.0, abs=1e-6)
    assert result.avoided_absolute > 0


def test_an_increase_after_the_baseline_is_negative_savings():
    series = straight_line(100.0, 2.0)
    series.loc[POST] = series.loc[POST] * 1.2
    result = trend_baseline(series, PRE, POST)
    assert result.avoided_percent == pytest.approx(-20.0, abs=1e-6)


def test_extrapolating_a_trend_that_stops_manufactures_savings():
    """The mechanism behind notebook 02's placebo result.

    A series that grows through the baseline period and then simply goes flat,
    with no intervention at all, is booked as savings purely because the fitted
    trend keeps rising. The size depends on how steep the trend was: here the
    line rises 2 units a year from 100, so it reaches 158 by 1999, the
    projection averages about 171 across the reporting period, and the 13 unit
    gap is reported as roughly 7.6% avoided energy that never happened.
    """
    series = straight_line(100.0, 2.0)
    series.loc[POST] = series.loc[1999]
    result = trend_baseline(series, PRE, POST)
    assert result.avoided_percent > 5, "a stalled trend should be booked as savings"
    assert result.cv_rmse < CV_RMSE_GUIDANCE_MONTHLY, "and the baseline still fits beautifully"
    assert result.passes_monthly_guidance()


def test_a_steeper_stalled_trend_manufactures_more_savings():
    """The fictitious saving scales with the baseline slope, not with anything real."""
    gentle = straight_line(100.0, 2.0)
    gentle.loc[POST] = gentle.loc[1999]
    steep = straight_line(100.0, 6.0)
    steep.loc[POST] = steep.loc[1999]
    assert (
        trend_baseline(steep, PRE, POST).avoided_percent
        > trend_baseline(gentle, PRE, POST).avoided_percent
    )


def test_baseline_period_need_not_be_contiguous():
    """ADR-0002 drops 2000 from the baseline, so gaps must be supported."""
    series = straight_line(100.0, 2.0)
    gapped = [y for y in PRE if y != 1985]
    result = trend_baseline(series, gapped, POST)
    assert result.avoided_percent == pytest.approx(0.0, abs=1e-8)


def test_too_few_baseline_years_raises():
    series = straight_line(100.0, 2.0)
    with pytest.raises(ValueError, match="baseline years"):
        trend_baseline(series, [1970, 1971], POST, degree=1)


def test_nmbe_is_near_zero_for_an_ordinary_least_squares_fit():
    rng = np.random.default_rng(0)
    series = straight_line(100.0, 2.0)
    series.loc[PRE] = series.loc[PRE] + rng.normal(0, 3, len(PRE))
    result = trend_baseline(series, PRE, POST)
    assert abs(result.nmbe) < 1e-8, "in-sample NMBE is zero by construction, not a validation"


def test_prepost_difference_reports_a_fall_as_positive_savings():
    series = flat(100.0)
    series.loc[POST] = 60.0
    assert prepost_difference(series, PRE, POST) == pytest.approx(40.0)


def test_prepost_difference_ignores_trend_and_so_misattributes_it():
    """A series that was already declining shows 'savings' with no intervention."""
    series = straight_line(200.0, -2.0)
    assert prepost_difference(series, PRE, POST) > 20


def test_result_projected_and_actual_cover_the_reporting_period():
    result = trend_baseline(straight_line(100.0, 2.0), PRE, POST)
    assert isinstance(result, BaselineResult)
    assert list(result.projected.index) == POST
    assert list(result.actual.index) == POST
