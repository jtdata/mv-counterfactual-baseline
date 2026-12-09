"""Difference in differences, checked against panels whose right answer is known."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mvbaseline.did import (
    did_closed_form,
    drift_adjusted_placebo,
    event_study,
    matching_scores,
    pairwise_did,
    parallel_trends_slope,
    two_way_fixed_effects,
    two_way_placebo,
)

PRE = list(range(1980, 2000))
POST = list(range(2001, 2011))
YEARS = PRE + POST


def panel(**series: list[float]) -> pd.DataFrame:
    return pd.DataFrame(series, index=pd.Index(YEARS, name="year"))


def scaled(base: list[float], factor: float) -> list[float]:
    """`base`, multiplied by `factor` in the post period only."""
    return [v * factor if YEARS[k] in POST else v for k, v in enumerate(base)]


def test_a_clean_donor_recovers_the_effect():
    base = [100.0 + 3 * i for i in range(len(YEARS))]
    frame = panel(WA=scaled(base, 0.6), TWIN=base)
    result = pairwise_did(frame, "WA", ["TWIN"], PRE, POST)
    assert result.loc["TWIN", "avoided_percent"] == pytest.approx(40.0, abs=1e-6)
    assert result.loc["TWIN", "log_did"] == pytest.approx(np.log(0.6), abs=1e-6)
    assert result.loc["TWIN", "additive_billion_btu"] < 0


def test_the_choice_of_comparator_moves_the_answer():
    """The finding notebook 04 is built around, on a panel where it is exact."""
    base = [100.0 + 3 * i for i in range(len(YEARS))]
    frame = panel(
        WA=scaled(base, 0.6),
        FLAT=base,
        ALSO_FELL=scaled(base, 0.8),
        ROSE=scaled(base, 1.25),
    )
    result = pairwise_did(frame, "WA", ["FLAT", "ALSO_FELL", "ROSE"], PRE, POST)
    assert result.loc["FLAT", "avoided_percent"] == pytest.approx(40.0, abs=1e-6)
    # Against a comparator that fell 20% on its own, only the extra fall shows.
    assert result.loc["ALSO_FELL", "avoided_percent"] == pytest.approx(25.0, abs=1e-6)
    # Against one that rose, the same treated path looks like a bigger saving.
    assert result.loc["ROSE", "avoided_percent"] == pytest.approx(52.0, abs=1e-6)
    spread = result["avoided_percent"].max() - result["avoided_percent"].min()
    assert spread == pytest.approx(27.0, abs=1e-6)


def test_a_donor_that_moved_with_the_treated_unit_hides_the_effect():
    base = [100.0 + 3 * i for i in range(len(YEARS))]
    frame = panel(WA=scaled(base, 0.6), CONTAMINATED=scaled(base, 0.6))
    result = pairwise_did(frame, "WA", ["CONTAMINATED"], PRE, POST)
    assert result.loc["CONTAMINATED", "avoided_percent"] == pytest.approx(0.0, abs=1e-6)


def test_two_way_fixed_effects_is_the_mean_of_the_pairwise_estimates():
    """The claim notebook 04 makes about what the panel regression is doing.

    Only holds because `pairwise_did` reports `log_did` as a difference of mean
    logs. Using the log of mean levels instead breaks it, which is how the
    inconsistency was found.
    """
    rng = np.random.default_rng(5)
    donors = {f"D{i}": list(rng.uniform(30, 900, len(YEARS))) for i in range(15)}
    frame = panel(WA=list(rng.uniform(80, 200, len(YEARS))), **donors)
    pairwise = pairwise_did(frame, "WA", list(donors), PRE, POST)
    fitted = two_way_fixed_effects(frame, "WA", list(donors), PRE, POST)
    assert pairwise["log_did"].mean() == pytest.approx(fitted.coefficient, abs=1e-9)


def test_two_way_fixed_effects_matches_the_closed_form():
    """The claim notebook 04 makes about what the regression is doing."""
    rng = np.random.default_rng(11)
    donors = {f"D{i}": list(rng.uniform(40, 400, len(YEARS))) for i in range(12)}
    frame = panel(WA=list(rng.uniform(80, 200, len(YEARS))), **donors)
    fitted = two_way_fixed_effects(frame, "WA", list(donors), PRE, POST)
    assert fitted.coefficient == pytest.approx(
        did_closed_form(frame, "WA", list(donors), PRE, POST), abs=1e-9
    )
    assert fitted.n_units == 13
    assert fitted.n_observations == 13 * len(YEARS)


def test_two_way_fixed_effects_recovers_a_known_effect():
    """Donors must share the treated unit's growth *in logs*, since that is the
    scale the estimator works on. Donors that are parallel in levels are not
    parallel in logs, and the estimate is then biased by construction rather
    than by anything in the data. Getting this wrong on the first attempt is
    what motivated `test_parallel_trends_is_a_log_scale_assumption` below.
    """
    treated = [100.0 * 1.03**t for t in range(len(YEARS))]
    base = {f"D{i}": [v * (0.5 + 0.4 * i) for v in treated] for i in range(8)}
    frame = panel(WA=scaled(treated, 0.7), **base)
    fitted = two_way_fixed_effects(frame, "WA", list(base), PRE, POST)
    assert fitted.avoided_percent == pytest.approx(30.0, abs=1e-6)


def test_two_way_fixed_effects_weights_every_donor_equally():
    """A tiny donor counts as much as a huge one. That is a property, not a bug."""
    base = [100.0 + 3 * i for i in range(len(YEARS))]
    tiny = [1.0 + 0.03 * i for i in range(len(YEARS))]
    huge = [10_000.0 + 300 * i for i in range(len(YEARS))]
    frame = panel(WA=scaled(base, 0.6), TINY=scaled(tiny, 0.5), HUGE=huge)
    fitted = two_way_fixed_effects(frame, "WA", ["TINY", "HUGE"], PRE, POST)
    # Mean donor log change is (log 0.5 + log 1) / 2, so the estimate lands
    # halfway between the two pairwise answers rather than near the big state.
    expected = np.log(0.6) - (np.log(0.5) + 0.0) / 2
    assert fitted.coefficient == pytest.approx(expected, abs=1e-9)


def test_event_study_is_zero_before_treatment_and_negative_after():
    base = [100.0 + 3 * i for i in range(len(YEARS))]
    frame = panel(WA=scaled(base, 0.6), A=base, B=[b * 1.5 for b in base])
    path = event_study(frame, "WA", ["A", "B"], YEARS, reference_year=1999)
    assert path.loc[PRE].abs().max() == pytest.approx(0.0, abs=1e-9)
    assert path.loc[2001] == pytest.approx(np.log(0.6), abs=1e-9)
    assert path.loc[1999] == 0.0


def test_event_study_sees_anticipation_the_two_period_estimator_misses():
    base = [100.0 + 3 * i for i in range(len(YEARS))]
    treated = list(base)
    treated[YEARS.index(1999)] *= 0.85  # acted on a year before treatment
    treated = [v * 0.6 if YEARS[k] in POST else v for k, v in enumerate(treated)]
    frame = panel(WA=treated, A=base)
    path = event_study(frame, "WA", ["A"], YEARS, reference_year=1998)
    assert path.loc[1998] == 0.0
    assert path.loc[1999] < -0.1, "the pre-treatment dip is visible"
    assert path.loc[1997] == pytest.approx(0.0, abs=1e-9), "earlier years are still flat"


def test_parallel_trends_slope_is_zero_on_parallel_data():
    base = [100.0 + 3 * i for i in range(len(YEARS))]
    frame = panel(WA=scaled(base, 0.6), A=base)
    path = event_study(frame, "WA", ["A"], YEARS, reference_year=1999)
    slope, _ = parallel_trends_slope(path, PRE)
    assert slope == pytest.approx(0.0, abs=1e-12)


def test_parallel_trends_slope_detects_a_diverging_pre_trend():
    # Both compound, the treated unit faster, so the log gap widens at a
    # constant rate of log(1.03) - log(1.01) per year.
    donor = [100.0 * 1.01**i for i in range(len(YEARS))]
    treated = [100.0 * 1.03**i for i in range(len(YEARS))]
    frame = panel(WA=treated, A=donor)
    path = event_study(frame, "WA", ["A"], YEARS, reference_year=1999)
    slope, r_squared = parallel_trends_slope(path, PRE)
    assert slope == pytest.approx(np.log(1.03) - np.log(1.01), abs=1e-9)
    assert r_squared > 0.999, "a constant-rate divergence is exactly linear in logs"


def test_parallel_trends_is_a_log_scale_assumption():
    """Series parallel in levels are not parallel in logs, and vice versa.

    Worth an explicit test because it is an easy and consequential mistake.
    Two units growing by the same number of units per year diverge in
    proportional terms whenever they start at different levels, so a design
    that assumes parallel trends in logs is making a different assumption from
    one that assumes them in levels. Neither is more correct; they are simply
    not the same claim, and the estimator here commits to logs.
    """
    small = [50.0 + 3 * i for i in range(len(YEARS))]
    large = [500.0 + 3 * i for i in range(len(YEARS))]
    frame = panel(WA=small, A=large)

    level_gap = pd.Series([a - b for a, b in zip(small, large, strict=True)], index=pd.Index(YEARS))
    assert level_gap.diff().dropna().abs().max() == pytest.approx(0.0, abs=1e-9), (
        "in levels the two are exactly parallel"
    )

    path = event_study(frame, "WA", ["A"], YEARS, reference_year=1999)
    slope, _ = parallel_trends_slope(path, PRE)
    assert abs(slope) > 1e-3, "in logs they are not"


def test_matching_criteria_disagree_about_the_best_comparator():
    """Each criterion is defensible and they pick different states."""
    treated = [100.0 + 3 * i for i in range(len(YEARS))]
    # Same size as the treated unit, but its shape wanders.
    same_size = [100.0 + 3 * i + 12 * (-1) ** i for i in range(len(YEARS))]
    # A tenth of the size, but the shape is an exact match.
    same_shape = [v / 10 for v in treated]
    frame = panel(WA=treated, SAME_SIZE=same_size, SAME_SHAPE=same_shape)
    scores = matching_scores(frame, "WA", ["SAME_SIZE", "SAME_SHAPE"], PRE)
    assert scores["level_distance"].idxmin() == "SAME_SIZE"
    assert scores["log_trend_rmse"].idxmin() == "SAME_SHAPE"


def test_matching_uses_only_pre_treatment_information():
    """Screening on the reporting period would select on the dependent variable."""
    base = [100.0 + 3 * i for i in range(len(YEARS))]
    frame = panel(WA=scaled(base, 0.6), A=base, B=[b * 0.9 for b in base])
    before = matching_scores(frame, "WA", ["A", "B"], PRE)

    wrecked = frame.copy()
    wrecked.loc[POST, "A"] = wrecked.loc[POST, "A"] * 100
    after = matching_scores(wrecked, "WA", ["A", "B"], PRE)
    pd.testing.assert_frame_equal(before, after)


def test_covariate_distance_is_optional_and_used_when_supplied():
    base = [100.0 + 3 * i for i in range(len(YEARS))]
    frame = panel(WA=base, A=base, B=base)
    assert "covariate_distance" not in matching_scores(frame, "WA", ["A", "B"], PRE).columns

    covariates = pd.DataFrame(
        {"size": [100.0, 101.0, 500.0], "share": [0.5, 0.51, 0.1]},
        index=["WA", "A", "B"],
    )
    scores = matching_scores(frame, "WA", ["A", "B"], PRE, covariates=covariates)
    assert scores["covariate_distance"].idxmin() == "A"


def test_treated_unit_cannot_be_its_own_comparator():
    base = [100.0 + 3 * i for i in range(len(YEARS))]
    frame = panel(WA=base, A=base)
    assert "WA" not in pairwise_did(frame, "WA", ["WA", "A"], PRE, POST).index
    assert "WA" not in matching_scores(frame, "WA", ["WA", "A"], PRE).index


def test_no_donors_raises():
    frame = panel(WA=[100.0] * len(YEARS))
    with pytest.raises(ValueError, match="no donors"):
        pairwise_did(frame, "WA", ["WA"], PRE, POST)
    with pytest.raises(ValueError, match="no donors"):
        two_way_fixed_effects(frame, "WA", ["WA"], PRE, POST)


def test_missing_years_raise():
    frame = panel(WA=[100.0] * len(YEARS), A=[90.0] * len(YEARS))
    with pytest.raises(ValueError, match="missing years"):
        pairwise_did(frame, "WA", ["A"], [1960, 1961], POST)


def test_non_positive_values_raise_rather_than_producing_nan():
    frame = panel(WA=[100.0] * len(YEARS), A=[0.0] * len(YEARS))
    with pytest.raises(ValueError, match=r"non-positive"):
        pairwise_did(frame, "WA", ["A"], PRE, POST)
    with pytest.raises(ValueError, match="positive"):
        two_way_fixed_effects(frame, "WA", ["A"], PRE, POST)


def test_event_study_rejects_a_reference_year_outside_the_window():
    frame = panel(WA=[100.0] * len(YEARS), A=[90.0] * len(YEARS))
    with pytest.raises(ValueError, match="reference year"):
        event_study(frame, "WA", ["A"], YEARS, reference_year=1960)


def test_two_way_placebo_ranks_a_real_effect_first():
    rng = np.random.default_rng(3)
    treated = [100.0 * 1.03**t for t in range(len(YEARS))]
    base = {
        f"D{i}": [v * (0.5 + 0.4 * i) * (1 + rng.normal(0, 0.02)) for v in treated]
        for i in range(8)
    }
    frame = panel(WA=scaled(treated, 0.7), **base)
    placebos = two_way_placebo(frame, "WA", list(base), PRE, POST)
    assert len(placebos) == 9
    assert placebos["avoided_percent"].idxmax() == "WA"
    assert placebos["is_treated"].sum() == 1


def test_two_way_placebo_keeps_the_treated_unit_out_of_placebo_controls():
    """If WA sat in a placebo's controls, its drop would make that placebo look
    like it rose, by a margin that depends on WA's effect. With WA excluded,
    doubling WA's effect leaves every placebo unchanged."""
    treated = [100.0 * 1.03**t for t in range(len(YEARS))]
    base = {
        f"D{i}": [
            v * (0.5 + 0.4 * i) * (1 + 0.01 * ((i * 7 + k) % 5)) for k, v in enumerate(treated)
        ]
        for i in range(6)
    }
    small = two_way_placebo(panel(WA=scaled(treated, 0.9), **base), "WA", list(base), PRE, POST)
    large = two_way_placebo(panel(WA=scaled(treated, 0.5), **base), "WA", list(base), PRE, POST)
    pd.testing.assert_series_equal(
        small.drop("WA")["avoided_percent"], large.drop("WA")["avoided_percent"]
    )


def test_drift_adjusted_placebo_removes_a_pure_pre_trend():
    """A treated unit that only drifts, with no effect, should come out near zero
    after the adjustment, while plain two-way fixed effects reports an effect."""
    treated = [100.0 * 1.03**t * 0.99**t for t in range(len(YEARS))]
    base = {
        f"D{i}": [
            100.0 * (0.5 + 0.3 * i) * 1.03**t * (1 + 0.002 * ((t * (i + 3)) % 4))
            for t in range(len(YEARS))
        ]
        for i in range(6)
    }
    frame = panel(WA=treated, **base)
    window = list(YEARS)
    table = drift_adjusted_placebo(frame, "WA", list(base), PRE, POST, window, PRE[-1])
    plain = two_way_fixed_effects(frame, "WA", list(base), PRE, POST).avoided_percent
    assert plain > 5
    assert abs(table.loc["WA", "avoided_percent"]) < 1.5
    assert table["is_treated"].sum() == 1 and len(table) == 7
