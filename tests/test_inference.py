"""Permutation inference and the predictor fit, on panels with known answers."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mvbaseline.inference import (
    add_signed_ratio,
    backdate,
    filter_on_pre_fit,
    gap_distribution,
    permutation_p_value,
    placebo_for_estimator,
    placebo_in_space,
    scaled_gap_distribution,
    single_comparator_placebos,
    variant_row,
)
from mvbaseline.predictors import standardise
from mvbaseline.synth import _weights_from_v, fit_with_predictors

PRE = list(range(1980, 2000))
POST = list(range(2001, 2011))
YEARS = PRE + POST


def panel(**series: list[float]) -> pd.DataFrame:
    return pd.DataFrame(series, index=pd.Index(YEARS, name="year"))


def wobbly(level: float, seed: int) -> list[float]:
    rng = np.random.default_rng(seed)
    return list(level + 3 * np.arange(len(YEARS)) + rng.normal(0, level * 0.02, len(YEARS)))


def treated_panel(effect: float = 0.6, n_donors: int = 8) -> pd.DataFrame:
    """Donors wander independently; the treated unit is their mean, then drops."""
    donors = {f"D{i}": wobbly(100 + 10 * i, seed=i) for i in range(n_donors)}
    mean_path = np.mean(np.column_stack(list(donors.values())), axis=1)
    treated = [v * effect if YEARS[k] in POST else v for k, v in enumerate(mean_path)]
    return panel(WA=list(treated), **donors)


def test_placebo_in_space_fits_every_unit():
    frame = treated_panel()
    donors = [c for c in frame.columns if c != "WA"]
    placebos = placebo_in_space(frame, "WA", donors, PRE, POST)
    assert len(placebos) == len(donors) + 1
    assert placebos["is_treated"].sum() == 1
    assert placebos.loc["WA", "is_treated"]


def test_the_treated_unit_is_excluded_from_every_placebo_pool():
    """Otherwise a treated state helps build an untreated state's counterfactual."""
    frame = treated_panel()
    donors = [c for c in frame.columns if c != "WA"]
    captured: list[list[str]] = []

    def recording_fitter(unit, pool):
        captured.append(list(pool))
        from mvbaseline.synth import fit_synthetic_control

        return fit_synthetic_control(frame, unit, pool, PRE, POST)

    placebo_in_space(frame, "WA", donors, PRE, POST, fitter=recording_fitter)
    for pool in captured[1:]:
        assert "WA" not in pool, "the treated unit leaked into a placebo donor pool"
    assert all(unit not in pool for unit, pool in zip(donors, captured[1:], strict=True))


def test_a_real_effect_ranks_first_and_a_null_panel_does_not():
    frame = treated_panel(effect=0.5)
    donors = [c for c in frame.columns if c != "WA"]
    placebos = placebo_in_space(frame, "WA", donors, PRE, POST)
    result = permutation_p_value(placebos)
    assert result.rank == 1
    assert result.p_value == pytest.approx(1 / len(placebos))
    assert result.smallest_attainable == pytest.approx(1 / len(placebos))


def test_an_untreated_panel_does_not_rank_first():
    """No effect anywhere, so the nominated unit should be unremarkable."""
    donors = {f"D{i}": wobbly(100 + 10 * i, seed=i) for i in range(9)}
    frame = panel(**donors)
    units = list(donors)
    placebos = placebo_in_space(frame, units[0], units[1:], PRE, POST)
    result = permutation_p_value(placebos)
    assert result.p_value > 1 / len(placebos), "a null panel should not be the most extreme"


def test_the_p_value_floor_is_reported_and_binds():
    frame = treated_panel(effect=0.3, n_donors=4)
    donors = [c for c in frame.columns if c != "WA"]
    result = permutation_p_value(placebo_in_space(frame, "WA", donors, PRE, POST))
    assert result.n_units == 5
    assert result.smallest_attainable == pytest.approx(0.2)
    assert result.p_value >= result.smallest_attainable


def test_permutation_requires_exactly_one_treated_row():
    frame = pd.DataFrame({"rmspe_ratio": [3.0, 1.0], "is_treated": [True, True]}, index=["A", "B"])
    with pytest.raises(ValueError, match="exactly one treated"):
        permutation_p_value(frame)


def test_filter_on_pre_fit_drops_badly_fitted_placebos_and_keeps_the_treated():
    placebos = pd.DataFrame(
        {
            "pre_rmspe": [10.0, 15.0, 400.0],
            "rmspe_ratio": [8.0, 2.0, 9.0],
            "is_treated": [True, False, False],
        },
        index=["WA", "GOOD", "AWFUL"],
    )
    kept = filter_on_pre_fit(placebos, multiple=5.0)
    assert set(kept.index) == {"WA", "GOOD"}
    assert "WA" in filter_on_pre_fit(placebos, multiple=0.001).index


def test_filter_on_pre_fit_can_change_the_p_value():
    """Why the multiple must be declared instead of chosen after the fact."""
    placebos = pd.DataFrame(
        {
            "pre_rmspe": [10.0, 12.0, 900.0, 950.0],
            "rmspe_ratio": [5.0, 1.5, 40.0, 30.0],
            "is_treated": [True, False, False, False],
        },
        index=["WA", "GOOD", "AWFUL1", "AWFUL2"],
    )
    assert permutation_p_value(placebos).rank == 3
    assert permutation_p_value(filter_on_pre_fit(placebos, multiple=5.0)).rank == 1


def test_filter_rejects_a_non_positive_multiple():
    placebos = pd.DataFrame({"pre_rmspe": [1.0], "is_treated": [True]}, index=["WA"])
    with pytest.raises(ValueError, match="positive"):
        filter_on_pre_fit(placebos, multiple=0.0)


def test_backdating_finds_nothing_when_nothing_happened():
    frame = treated_panel(effect=0.5)
    donors = [c for c in frame.columns if c != "WA"]
    fitted = backdate(
        frame,
        "WA",
        donors,
        fake_treatment_year=1993,
        real_baseline_start=1980,
        real_treatment_year=2001,
        anticipation_years=(2000,),
    )
    assert abs(fitted.avoided_percent) < 5, "no effect existed before 1993"
    assert max(fitted.post_years) < 2000, "the fake window must clear the real intervention"


def test_backdating_never_touches_the_real_treatment_or_anticipation_years():
    frame = treated_panel()
    donors = [c for c in frame.columns if c != "WA"]
    fitted = backdate(
        frame,
        "WA",
        donors,
        fake_treatment_year=1990,
        real_baseline_start=1980,
        real_treatment_year=2001,
        anticipation_years=(2000,),
    )
    used = set(fitted.pre_years) | set(fitted.post_years)
    assert used.isdisjoint({2000, 2001}), "contaminated years leaked into the backdated fit"


def test_backdating_too_early_or_too_late_raises():
    frame = treated_panel()
    donors = [c for c in frame.columns if c != "WA"]
    with pytest.raises(ValueError, match="baseline years"):
        backdate(
            frame,
            "WA",
            donors,
            fake_treatment_year=1981,
            real_baseline_start=1980,
            real_treatment_year=2001,
            anticipation_years=(2000,),
        )
    with pytest.raises(ValueError, match="no reporting years"):
        backdate(
            frame,
            "WA",
            donors,
            fake_treatment_year=2000,
            real_baseline_start=1980,
            real_treatment_year=2001,
            anticipation_years=(2000,),
        )


def test_gap_distribution_covers_every_unit_and_year():
    frame = treated_panel()
    donors = [c for c in frame.columns if c != "WA"]
    gaps = gap_distribution(frame, "WA", donors, PRE, POST)
    assert list(gaps.index) == YEARS
    assert set(gaps.columns) == {"WA", *donors}


def test_scaled_gaps_are_proportional_not_absolute():
    """A big state and a small state with the same proportional fall must match.

    A flat baseline is used on purpose. With a growing baseline the gap in a
    given reporting year is a larger share of the *baseline mean* than of that
    year's level, so the scaled value is not the drop percentage. Getting that
    wrong is what this fixture originally did.
    """
    flat = [100.0] * len(YEARS)
    big_flat = [5000.0] * len(YEARS)
    fell = [v * 0.7 if YEARS[k] in POST else v for k, v in enumerate(flat)]
    big_fell = [v * 0.7 if YEARS[k] in POST else v for k, v in enumerate(big_flat)]
    frame = panel(SMALL=fell, BIG=big_fell, FLAT_SMALL=flat, FLAT_BIG=big_flat)

    small_raw = gap_distribution(frame, "SMALL", ["FLAT_SMALL", "FLAT_BIG"], PRE, POST)
    big_raw = gap_distribution(frame, "BIG", ["FLAT_SMALL", "FLAT_BIG"], PRE, POST)
    assert small_raw.loc[2005, "SMALL"] == pytest.approx(-30.0, abs=0.1)
    assert big_raw.loc[2005, "BIG"] == pytest.approx(-1500.0, abs=5.0)

    small_scaled = scaled_gap_distribution(frame, "SMALL", ["FLAT_SMALL", "FLAT_BIG"], PRE, POST)
    big_scaled = scaled_gap_distribution(frame, "BIG", ["FLAT_SMALL", "FLAT_BIG"], PRE, POST)
    assert small_scaled.loc[2005, "SMALL"] == pytest.approx(-30.0, abs=0.1)
    assert big_scaled.loc[2005, "BIG"] == pytest.approx(-30.0, abs=0.1)


def test_predictor_fit_recovers_a_known_effect():
    frame = treated_panel(effect=0.6)
    donors = [c for c in frame.columns if c != "WA"]
    predictors = standardise(
        pd.DataFrame(
            {
                "early": frame.loc[1980:1989].mean(),
                "late": frame.loc[1990:1999].mean(),
                "noise": pd.Series(
                    np.random.default_rng(1).normal(size=len(frame.columns)),
                    index=frame.columns,
                ),
            }
        ).T
    )
    fitted = fit_with_predictors(frame, predictors, "WA", donors, PRE, POST, restarts=6)
    assert fitted.avoided_percent == pytest.approx(40.0, abs=4.0)
    assert fitted.predictor_weights.sum() == pytest.approx(1.0, abs=1e-9)
    assert (fitted.predictor_weights >= 0).all()
    assert fitted.weights.sum() == pytest.approx(1.0, abs=1e-9)


def test_predictor_fit_is_reproducible_from_its_seed():
    frame = treated_panel()
    donors = [c for c in frame.columns if c != "WA"]
    predictors = standardise(
        pd.DataFrame({"a": frame.loc[1980:1989].mean(), "b": frame.loc[1990:1999].mean()}).T
    )
    first = fit_with_predictors(frame, predictors, "WA", donors, PRE, POST, restarts=5, seed=7)
    second = fit_with_predictors(frame, predictors, "WA", donors, PRE, POST, restarts=5, seed=7)
    pd.testing.assert_series_equal(first.predictor_weights, second.predictor_weights)
    pd.testing.assert_series_equal(first.weights, second.weights)


def test_v_prefers_the_predictor_that_selects_the_better_donor():
    """V is chosen for outcome fit, so the predictor that picks GOOD should win.

    Two donors. GOOD reproduces the treated unit's baseline exactly; BAD does
    not. Two predictors, each pointing at a different donor. Because the outer
    objective is pre-treatment outcome error, the optimiser must load onto the
    predictor whose implied donor tracks the baseline.
    """
    good = [100.0 + 3 * i for i in range(len(YEARS))]
    bad = [400.0 - 5 * i for i in range(len(YEARS))]
    treated = [v * 0.6 if YEARS[k] in POST else v for k, v in enumerate(good)]
    frame = panel(WA=treated, GOOD=good, BAD=bad)

    predictors = standardise(
        pd.DataFrame(
            {
                "points_at_good": pd.Series({"WA": 1.0, "GOOD": 1.0, "BAD": 9.0}),
                "points_at_bad": pd.Series({"WA": 5.0, "GOOD": 9.0, "BAD": 5.0}),
            }
        ).T
    )
    fitted = fit_with_predictors(frame, predictors, "WA", ["GOOD", "BAD"], PRE, POST, restarts=8)
    assert fitted.weights["GOOD"] > 0.95, "the better-fitting donor should be chosen"
    assert fitted.predictor_weights["points_at_good"] > fitted.predictor_weights["points_at_bad"]
    assert fitted.avoided_percent == pytest.approx(40.0, abs=1.0)


def test_optimised_v_never_fits_worse_than_uniform_v():
    """The weakest correctness guarantee the outer search must meet."""
    frame = treated_panel()
    donors = [c for c in frame.columns if c != "WA"]
    rng = np.random.default_rng(4)
    predictors = standardise(
        pd.DataFrame(
            {
                "baseline_mean": frame.loc[PRE].mean(),
                "noise": pd.Series(rng.normal(size=len(frame.columns)), index=frame.columns),
            }
        ).T
    )
    uniform = np.full(len(predictors), 1 / len(predictors))
    uniform_weights = _weights_from_v(
        uniform,
        predictors.loc[:, donors].to_numpy(float),
        predictors.loc[:, "WA"].to_numpy(float),
    )
    y = frame.loc[PRE, "WA"].to_numpy(float)
    x = frame.loc[PRE, donors].to_numpy(float)
    uniform_rmspe = float(np.sqrt(((y - x @ uniform_weights) ** 2).mean()))

    fitted = fit_with_predictors(frame, predictors, "WA", donors, PRE, POST, restarts=8)
    assert fitted.pre_rmspe <= uniform_rmspe + 1e-9


def test_the_predictor_weights_can_be_unidentified():
    """A property notebook 05 has to report rather than hide.

    On this panel the optimiser returns a `V` loading almost entirely on a pure
    noise predictor, and that is not a failure: the pre-treatment outcome error
    it achieves is identical to the error at `V` concentrated on the genuinely
    informative predictor, to the tolerance of the inner solver. Both choose the
    same donor
    weights. The outer objective is flat, so `V` is not identified, and a
    reported `V` is one point from a set the data cannot distinguish.
    """
    frame = treated_panel()
    donors = [c for c in frame.columns if c != "WA"]
    rng = np.random.default_rng(4)
    predictors = standardise(
        pd.DataFrame(
            {
                "baseline_mean": frame.loc[PRE].mean(),
                "noise": pd.Series(rng.normal(size=len(frame.columns)), index=frame.columns),
            }
        ).T
    )
    donor_predictors = predictors.loc[:, donors].to_numpy(float)
    treated_predictors = predictors.loc[:, "WA"].to_numpy(float)
    y = frame.loc[PRE, "WA"].to_numpy(float)
    x = frame.loc[PRE, donors].to_numpy(float)

    def rmspe_at(v):
        w = _weights_from_v(
            np.clip(np.asarray(v, dtype=float), 1e-12, None), donor_predictors, treated_predictors
        )
        return float(np.sqrt(((y - x @ w) ** 2).mean())), w

    informative_rmspe, informative_w = rmspe_at([1.0, 0.0])
    fitted = fit_with_predictors(frame, predictors, "WA", donors, PRE, POST, restarts=8)

    assert fitted.predictor_weights["noise"] > 0.9, "the search lands on the noise predictor"
    assert fitted.pre_rmspe == pytest.approx(informative_rmspe, abs=1e-8), (
        "yet it fits the baseline exactly as well"
    )
    np.testing.assert_allclose(fitted.weights[donors].to_numpy(), informative_w, atol=1e-9)


def test_predictor_balance_reports_every_predictor():
    frame = treated_panel()
    donors = [c for c in frame.columns if c != "WA"]
    predictors = standardise(
        pd.DataFrame({"a": frame.loc[1980:1989].mean(), "b": frame.loc[1990:1999].mean()}).T
    )
    fitted = fit_with_predictors(frame, predictors, "WA", donors, PRE, POST, restarts=4)
    assert list(fitted.predictor_balance.index) == ["a", "b"]
    assert set(fitted.predictor_balance.columns) == {"treated", "synthetic", "gap", "V"}


def test_predictor_fit_rejects_a_unit_missing_from_the_predictors():
    frame = treated_panel()
    donors = [c for c in frame.columns if c != "WA"]
    predictors = standardise(pd.DataFrame({"a": frame.loc[PRE].mean()}).T).drop(columns=[donors[0]])
    with pytest.raises(ValueError, match="missing units"):
        fit_with_predictors(frame, predictors, "WA", donors, PRE, POST, restarts=2)


def test_placebo_for_estimator_ranks_a_real_effect_first_for_any_estimator():
    from mvbaseline.estimators import two_way_fixed_effects_estimator

    outcome = treated_panel(effect=0.6)
    donors = [c for c in outcome.columns if c != "WA"]
    placebos = placebo_for_estimator(
        outcome, "WA", donors, PRE, POST, two_way_fixed_effects_estimator
    )
    assert len(placebos) == len(donors) + 1
    assert permutation_p_value(placebos, "avoided_percent").rank == 1
    assert permutation_p_value(placebos, "rmspe_ratio").rank == 1


def test_placebo_for_estimator_keeps_the_treated_unit_out_of_placebo_pools():
    from mvbaseline.estimators import two_way_fixed_effects_estimator

    outcome = treated_panel(effect=0.6)
    donors = [c for c in outcome.columns if c != "WA"]
    seen = []

    def spy(frame, unit, pool, pre, post):
        seen.append((unit, list(pool)))
        return two_way_fixed_effects_estimator(frame, unit, pool, pre, post)

    placebo_for_estimator(outcome, "WA", donors, PRE, POST, spy)
    assert all("WA" not in pool for unit, pool in seen if unit != "WA")


def test_signed_ratio_is_negative_where_use_rose():
    frame = pd.DataFrame(
        {"rmspe_ratio": [5.0, 3.0], "avoided_percent": [20.0, -20.0], "is_treated": [True, False]},
        index=["WA", "D0"],
    )
    signed = add_signed_ratio(frame)
    assert signed.loc["WA", "signed_ratio"] == 5.0
    assert signed.loc["D0", "signed_ratio"] == -3.0
    assert "signed_ratio" not in frame


def test_single_comparator_placebos_rank_a_real_effect_first_against_every_comparator():
    from mvbaseline.estimators import two_way_fixed_effects_estimator

    outcome = treated_panel(effect=0.6, n_donors=6)
    comparators = [c for c in outcome.columns if c != "WA"]
    table = single_comparator_placebos(
        outcome, "WA", comparators, PRE, POST, two_way_fixed_effects_estimator
    )
    assert list(table.index) == comparators
    assert (table["units"] == len(comparators)).all()
    assert (table["p on avoided %"] == table["floor"]).all()


def test_variant_row_reports_both_tests():
    placebos = placebo_in_space(
        treated_panel(effect=0.6), "WA", [f"D{i}" for i in range(8)], PRE, POST
    )
    row = variant_row("registered", placebos)
    assert row["registered rank"] == 1 and row["units"] == 9
    assert row["p on avoided %"] == pytest.approx(1 / 9)
