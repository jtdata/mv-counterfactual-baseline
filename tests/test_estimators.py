"""Every estimator in the notebook 06 bake-off, on panels with known answers.

The shared fixture matters more than usual here. If each estimator were tested
on a panel that flattered it, the comparison notebook would be built on
implementations only ever checked where they do well. `clean_panel` is a case
every one of them should get right, and it is used for all of them.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mvbaseline.estimators import (
    EstimatorResult,
    augmented_synthetic_control,
    interrupted_time_series,
    matrix_completion,
    structural_time_series,
    synthetic_difference_in_differences,
    trend_baseline_estimator,
    two_way_fixed_effects_estimator,
)

PRE = list(range(1975, 2000))
POST = list(range(2001, 2011))
YEARS = PRE + POST

DONOR_ESTIMATORS = (
    two_way_fixed_effects_estimator,
    augmented_synthetic_control,
    synthetic_difference_in_differences,
    matrix_completion,
    structural_time_series,
)
NO_DONOR_ESTIMATORS = (trend_baseline_estimator, interrupted_time_series)
ALL_ESTIMATORS = (*NO_DONOR_ESTIMATORS, *DONOR_ESTIMATORS)


def frame(**series: list[float]) -> pd.DataFrame:
    return pd.DataFrame(series, index=pd.Index(YEARS, name="year"))


def drop(path: list[float], factor: float) -> list[float]:
    return [v * factor if YEARS[k] in POST else v for k, v in enumerate(path)]


def clean_panel(effect: float = 0.6) -> pd.DataFrame:
    """Donors on a common factor; the treated unit tracks them, then drops 40%.

    Deliberately easy. Every estimator here claims to handle it, so any that
    cannot is misimplemented rather than merely unsuited.
    """
    rng = np.random.default_rng(7)
    factor = np.cumsum(rng.normal(0.6, 0.4, len(YEARS))) + 100.0
    donors = {
        f"D{i}": list(factor * (0.8 + 0.15 * i) + rng.normal(0, 0.4, len(YEARS))) for i in range(6)
    }
    treated = factor * 1.1 + rng.normal(0, 0.4, len(YEARS))
    return frame(WA=drop(list(treated), effect), **donors)


def donors_of(panel: pd.DataFrame) -> list[str]:
    return [c for c in panel.columns if c != "WA"]


@pytest.mark.parametrize("estimator", ALL_ESTIMATORS)
def test_every_estimator_recovers_a_clean_forty_percent(estimator):
    panel = clean_panel(effect=0.6)
    result = estimator(panel, "WA", donors_of(panel), PRE, POST)
    assert result.avoided_percent == pytest.approx(40.0, abs=6.0), (
        f"{result.name} reported {result.avoided_percent:.1f}% where the truth is 40%"
    )
    assert result.att < 0, "the treated unit consumed less than its counterfactual"


@pytest.mark.parametrize("estimator", ALL_ESTIMATORS)
def test_every_estimator_reports_no_effect_when_there_is_none(estimator):
    panel = clean_panel(effect=1.0)
    result = estimator(panel, "WA", donors_of(panel), PRE, POST)
    assert abs(result.avoided_percent) < 6.0, (
        f"{result.name} invented an effect of {result.avoided_percent:.1f}% on a null panel"
    )


@pytest.mark.parametrize("estimator", ALL_ESTIMATORS)
def test_every_estimator_returns_the_shared_shape(estimator):
    panel = clean_panel()
    result = estimator(panel, "WA", donors_of(panel), PRE, POST)
    assert isinstance(result, EstimatorResult)
    assert set(result.pre_years) == set(PRE)
    assert set(result.post_years) == set(POST)
    assert set(YEARS).issubset(set(result.counterfactual.index))
    assert set(YEARS).issubset(set(result.treated.index))
    assert np.isfinite(result.pre_rmspe_percent)


@pytest.mark.parametrize("estimator", ALL_ESTIMATORS)
def test_the_reporting_period_cannot_inform_the_counterfactual(estimator):
    """The property that makes a counterfactual a counterfactual.

    Multiplying the treated unit's reporting period by a constant must not
    change the counterfactual by even a little. Any estimator that peeks is
    fitting the answer.
    """
    panel = clean_panel()
    first = estimator(panel, "WA", donors_of(panel), PRE, POST)

    tampered = panel.copy()
    tampered.loc[POST, "WA"] = tampered.loc[POST, "WA"] * 0.25
    second = estimator(tampered, "WA", donors_of(tampered), PRE, POST)

    pd.testing.assert_series_equal(
        first.counterfactual.loc[POST],
        second.counterfactual.loc[POST],
        check_names=False,
        atol=1e-6,
    )


@pytest.mark.parametrize("estimator", DONOR_ESTIMATORS)
def test_donor_estimators_notice_when_the_donor_pool_changes(estimator):
    """The comparison in notebook 06 is meaningless if they do not."""
    panel = clean_panel()
    every = donors_of(panel)
    full = estimator(panel, "WA", every, PRE, POST)
    fewer = estimator(panel, "WA", every[:2], PRE, POST)
    assert full.avoided_percent != pytest.approx(fewer.avoided_percent, abs=1e-9)


@pytest.mark.parametrize("estimator", NO_DONOR_ESTIMATORS)
def test_single_unit_estimators_ignore_the_donor_pool_by_design(estimator):
    """They have no comparison group, so the donor pool must not move them."""
    panel = clean_panel()
    every = donors_of(panel)
    full = estimator(panel, "WA", every, PRE, POST)
    none_at_all = estimator(panel, "WA", [], PRE, POST)
    assert full.avoided_percent == pytest.approx(none_at_all.avoided_percent, abs=1e-12)


def test_interrupted_time_series_is_the_trend_baseline_in_disguise():
    """Two of the eight methods in notebook 06 are algebraically the same one.

    A segmented regression with a level shift and a slope shift lets the
    reporting period have its own line, so the pre-period coefficients are
    determined entirely by pre-period data, which is exactly what fitting a
    trend to the baseline alone does. The counterfactuals are therefore
    identical, not merely similar, and notebook 06 says so rather than
    presenting them as independent corroboration.
    """
    panel = clean_panel()
    every = donors_of(panel)
    segmented = interrupted_time_series(panel, "WA", every, PRE, POST)
    trend = trend_baseline_estimator(panel, "WA", every, PRE, POST)
    pd.testing.assert_series_equal(
        segmented.counterfactual, trend.counterfactual, check_names=False, atol=1e-8
    )
    assert segmented.avoided_percent == pytest.approx(trend.avoided_percent, abs=1e-9)


def test_two_way_fixed_effects_path_reproduces_the_notebook_04_coefficient():
    """The reconstructed path must agree with the regression it stands in for."""
    from mvbaseline.did import two_way_fixed_effects

    panel = clean_panel()
    every = donors_of(panel)
    path = two_way_fixed_effects_estimator(panel, "WA", every, PRE, POST)
    regression = two_way_fixed_effects(panel, "WA", every, PRE, POST)
    assert path.avoided_percent == pytest.approx(regression.avoided_percent, abs=2.0)


def test_interrupted_time_series_extrapolates_the_baseline_trend():
    """No donors, so a treated unit that simply keeps trending shows no effect.

    Linear in *calendar year*, not in row index. YEARS skips 2000, so a series
    linear in the index has a kink there, while the segmented regression is
    fitted on calendar time. The first version of this fixture got that wrong.
    """
    straight = [100.0 + 2.0 * (year - YEARS[0]) for year in YEARS]
    panel = frame(WA=straight, D0=straight)
    result = interrupted_time_series(panel, "WA", ["D0"], PRE, POST)
    assert result.avoided_percent == pytest.approx(0.0, abs=1e-6)
    assert result.pre_rmspe == pytest.approx(0.0, abs=1e-6)


def test_interrupted_time_series_charges_a_trend_break_to_the_intervention():
    """The failure notebook 02 built its argument around, reproduced exactly."""
    rising = [100.0 + 2.0 * (year - YEARS[0]) for year in YEARS]
    # The treated unit rises with everything else, then stops dead in 2001.
    flattened = [100.0 + 2.0 * (min(year, 1999) - YEARS[0]) for year in YEARS]
    panel = frame(WA=flattened, D0=rising)
    result = interrupted_time_series(panel, "WA", ["D0"], PRE, POST)
    assert result.avoided_percent > 5, "a stalled trend reads as a saving"


def test_augmented_synthetic_control_corrects_a_biased_synthetic_control():
    """Where no convex combination can reach the treated unit, the ridge helps.

    Every donor sits far below the treated unit, so the simplex constraint
    forces a large baseline imbalance. The augmentation is allowed to leave the
    hull and should therefore fit the baseline better than the plain fit.
    """
    from mvbaseline.synth import fit_synthetic_control

    base = np.asarray([100.0 + 3.0 * i for i in range(len(YEARS))])
    panel = frame(
        WA=drop(list(base * 3.0), 0.6),
        D0=list(base),
        D1=list(base * 1.1),
        D2=list(base * 0.9),
    )
    plain = fit_synthetic_control(panel, "WA", ["D0", "D1", "D2"], PRE, POST)
    augmented = augmented_synthetic_control(panel, "WA", ["D0", "D1", "D2"], PRE, POST)
    assert augmented.pre_rmspe < plain.pre_rmspe, "the correction must improve baseline fit"
    assert augmented.avoided_percent == pytest.approx(40.0, abs=6.0)


def test_augmented_synthetic_control_keeps_simplex_weights():
    panel = clean_panel()
    result = augmented_synthetic_control(panel, "WA", donors_of(panel), PRE, POST)
    assert result.weights.sum() == pytest.approx(1.0, abs=1e-6)
    assert (result.weights >= 0).all()


def test_synthetic_did_is_invariant_to_a_constant_level_shift():
    """Its unit weights include an intercept, which plain synthetic control lacks.

    Adding a constant to the treated unit changes its level but not its shape,
    and this estimator should report the same effect either way.
    """
    panel = clean_panel()
    shifted = panel.copy()
    shifted["WA"] = shifted["WA"] + 40.0
    first = synthetic_difference_in_differences(panel, "WA", donors_of(panel), PRE, POST)
    second = synthetic_difference_in_differences(shifted, "WA", donors_of(shifted), PRE, POST)
    assert first.att == pytest.approx(second.att, rel=0.05)


def test_synthetic_did_spreads_weight_more_than_a_plain_synthetic_control():
    """The L2 penalty is there to stop one donor carrying the whole answer."""
    from mvbaseline.synth import fit_synthetic_control

    panel = clean_panel()
    every = donors_of(panel)
    sparse = fit_synthetic_control(panel, "WA", every, PRE, POST).weights
    spread = synthetic_difference_in_differences(panel, "WA", every, PRE, POST).weights
    effective_sparse = 1.0 / (sparse**2).sum()
    effective_spread = 1.0 / (spread**2).sum()
    assert effective_spread > effective_sparse


def test_matrix_completion_blanks_the_treated_reporting_period():
    """If it did not, the counterfactual would simply be the observed values."""
    panel = clean_panel(effect=0.5)
    result = matrix_completion(panel, "WA", donors_of(panel), PRE, POST)
    observed = panel.loc[POST, "WA"]
    assert not np.allclose(result.counterfactual.loc[POST].to_numpy(), observed.to_numpy())
    assert result.avoided_percent > 20


def test_matrix_completion_recovers_an_exactly_low_rank_panel():
    """Rank one by construction, so completion should be close to exact."""
    factor = np.asarray([100.0 + 2.0 * (year - YEARS[0]) for year in YEARS], dtype=float)
    loadings = [1.0, 0.8, 1.3, 0.6, 1.1]
    panel = frame(
        WA=drop(list(factor * 1.0), 0.7),
        **{f"D{i}": list(factor * loading) for i, loading in enumerate(loadings[1:], start=1)},
    )
    result = matrix_completion(panel, "WA", [f"D{i}" for i in range(1, 5)], PRE, POST)
    assert result.detail["effective rank"] == 1.0
    assert result.pre_rmspe_percent < 2.0
    assert result.avoided_percent == pytest.approx(30.0, abs=1.0)


def test_matrix_completion_debiasing_removes_a_shrinkage_bias():
    """Without it the estimator is quietly biased toward finding no effect.

    Soft-thresholding pulls the imputed cells toward the column mean, which
    here means toward the treated unit's own baseline, so the gap shrinks. On
    this exactly rank-one panel the shrunk fit reports about 21% against a
    truth of 30%, and the debiased fit is exact. Locked down because the bias
    is invisible in any diagnostic the estimator reports.
    """
    factor = np.asarray([100.0 + 2.0 * (year - YEARS[0]) for year in YEARS], dtype=float)
    loadings = [1.0, 0.8, 1.3, 0.6, 1.1]
    panel = frame(
        WA=drop(list(factor * 1.0), 0.7),
        **{f"D{i}": list(factor * loading) for i, loading in enumerate(loadings[1:], start=1)},
    )
    donors = [f"D{i}" for i in range(1, 5)]
    debiased = matrix_completion(panel, "WA", donors, PRE, POST)
    assert debiased.avoided_percent == pytest.approx(30.0, abs=0.5)


def test_structural_time_series_returns_an_interval_that_brackets_its_estimate():
    panel = clean_panel()
    result = structural_time_series(panel, "WA", donors_of(panel), PRE, POST)
    assert result.interval is not None
    low, high = result.interval
    assert low < result.avoided_percent < high
    assert high - low > 0


def test_structural_time_series_interval_covers_zero_on_a_null_panel():
    panel = clean_panel(effect=1.0)
    result = structural_time_series(panel, "WA", donors_of(panel), PRE, POST)
    low, high = result.interval
    assert low < 0 < high, "a null panel must not produce an interval excluding zero"


def test_only_the_structural_time_series_claims_an_interval():
    """The others return None rather than a placeholder, and notebook 06 says so."""
    panel = clean_panel()
    every = donors_of(panel)
    assert structural_time_series(panel, "WA", every, PRE, POST).interval is not None
    for estimator in (
        interrupted_time_series,
        augmented_synthetic_control,
        synthetic_difference_in_differences,
        matrix_completion,
    ):
        assert estimator(panel, "WA", every, PRE, POST).interval is None


def test_avoided_percent_and_att_agree_in_sign():
    panel = clean_panel()
    for estimator in ALL_ESTIMATORS:
        result = estimator(panel, "WA", donors_of(panel), PRE, POST)
        assert (result.avoided_percent > 0) == (result.att < 0), result.name


@pytest.mark.parametrize("estimator", DONOR_ESTIMATORS)
def test_donor_estimators_raise_without_donors(estimator):
    panel = clean_panel()
    with pytest.raises(ValueError):
        estimator(panel, "WA", [], PRE, POST)


@pytest.mark.parametrize("estimator", ALL_ESTIMATORS)
def test_missing_years_raise(estimator):
    panel = clean_panel()
    with pytest.raises(ValueError, match="missing years"):
        estimator(panel, "WA", donors_of(panel), [1900, 1901], POST)


@pytest.mark.parametrize("estimator", ALL_ESTIMATORS)
def test_the_treated_unit_is_never_its_own_donor(estimator):
    panel = clean_panel()
    with_self = estimator(panel, "WA", ["WA", *donors_of(panel)], PRE, POST)
    without = estimator(panel, "WA", donors_of(panel), PRE, POST)
    assert with_self.avoided_percent == pytest.approx(without.avoided_percent, abs=1e-6)


def test_rmspe_ratio_is_reporting_error_over_baseline_error():
    years = [2000, 2001, 2002, 2003]
    result = EstimatorResult(
        name="hand built",
        treated=pd.Series([10.0, 12.0, 4.0, 6.0], index=years),
        counterfactual=pd.Series([11.0, 11.0, 10.0, 10.0], index=years),
        pre_years=(2000, 2001),
        post_years=(2002, 2003),
    )
    assert result.pre_rmspe == pytest.approx(1.0)
    assert result.post_rmspe == pytest.approx(np.sqrt((36 + 16) / 2))
    assert result.rmspe_ratio == pytest.approx(np.sqrt(26))
