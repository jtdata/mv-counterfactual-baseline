import numpy as np
import pandas as pd
import pytest

from mvbaseline.utility_case import (
    avoided_percent,
    gap_slope,
    group_did,
    group_event_study,
    randomization_inference,
)

YEARS = list(range(1990, 2011))
PRE = [y for y in YEARS if y < 2005]
POST = [y for y in YEARS if y >= 2005]


def panel(effect=0.0, n_treated=4, n_controls=5, seed=0):
    rng = np.random.default_rng(seed)
    frame = {}
    for i in range(n_treated + n_controls):
        level = np.log(10 + i) + 0.01 * np.arange(len(YEARS)) + rng.normal(0, 0.01, len(YEARS))
        if i < n_treated:
            level = level + np.where(np.isin(YEARS, POST), effect, 0.0)
        frame[f"U{i}"] = level
    out = pd.DataFrame(frame, index=YEARS)
    return (
        out,
        [f"U{i}" for i in range(n_treated)],
        [f"U{i}" for i in range(n_treated, n_treated + n_controls)],
    )


def test_group_did_recovers_a_known_effect():
    logs, treated, controls = panel(effect=-0.1)
    assert group_did(logs, treated, controls, PRE, POST) == pytest.approx(-0.1, abs=0.02)
    assert avoided_percent(-0.1) == pytest.approx(9.516, abs=1e-3)


def test_group_did_equals_two_way_fixed_effects_regression():
    logs, treated, controls = panel(effect=-0.05, seed=3)
    units = treated + controls
    long = (
        logs[units]
        .rename_axis("year")
        .reset_index()
        .melt(id_vars="year", var_name="unit", value_name="y")
    )
    long["d"] = (long["unit"].isin(treated) & long["year"].isin(POST)).astype(float)
    design = pd.concat(
        [
            pd.Series(1.0, index=long.index),
            pd.get_dummies(long["unit"], drop_first=True, dtype=float),
            pd.get_dummies(long["year"], drop_first=True, dtype=float),
            long["d"],
        ],
        axis=1,
    ).to_numpy(float)
    beta, *_ = np.linalg.lstsq(design, long["y"].to_numpy(float), rcond=None)
    assert group_did(logs, treated, controls, PRE, POST) == pytest.approx(beta[-1], abs=1e-9)


def test_randomization_inference_rejects_a_real_effect_and_not_a_null():
    logs, treated, controls = panel(effect=-0.2, n_treated=6, n_controls=8)
    real = randomization_inference(logs, treated, controls, PRE, POST, draws=2000, seed=1)
    assert real["p_value"] < 0.01
    logs, treated, controls = panel(effect=0.0, n_treated=6, n_controls=8, seed=5)
    null = randomization_inference(logs, treated, controls, PRE, POST, draws=2000, seed=1)
    assert null["p_value"] > 0.05
    assert null["floor"] == pytest.approx(1 / 2001)


def test_weights_change_the_estimate_only_when_units_differ():
    logs, treated, controls = panel(effect=-0.1)
    equal = pd.Series(1.0, index=treated + controls)
    assert group_did(logs, treated, controls, PRE, POST, equal) == pytest.approx(
        group_did(logs, treated, controls, PRE, POST)
    )
    with pytest.raises(ValueError):
        group_did(logs, treated, controls, PRE, POST, equal.drop(treated[0]))


def test_event_study_is_zero_at_reference_and_band_brackets_null_years():
    logs, treated, controls = panel(effect=-0.2)
    study = group_event_study(logs, treated, controls, PRE[-1], draws=200, seed=2)
    assert study.loc[PRE[-1], "gap"] == pytest.approx(0.0)
    assert (study.loc[POST, "gap"] < study.loc[POST, "band 5th"]).all()


def test_gap_slope_reads_a_linear_drift_in_log_points():
    gap = pd.Series(0.02 * np.arange(len(YEARS)), index=YEARS)
    slope, r2 = gap_slope(gap, PRE)
    assert slope == pytest.approx(2.0)
    assert r2 == pytest.approx(1.0)
