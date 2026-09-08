"""Synthetic control, checked against panels whose right answer is known."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mvbaseline.synth import fit_synthetic_control

PRE = list(range(1980, 2000))
POST = list(range(2001, 2011))
YEARS = PRE + POST


def panel(**series: list[float]) -> pd.DataFrame:
    return pd.DataFrame(series, index=pd.Index(YEARS, name="year"))


def test_an_exact_donor_gets_all_the_weight():
    """If one donor reproduces the treated unit exactly, it should win outright."""
    base = [100 + 2 * i for i in range(len(YEARS))]
    noise = [50 + 5 * i for i in range(len(YEARS))]
    frame = panel(WA=base, GOOD=base, BAD=noise)
    fit = fit_synthetic_control(frame, "WA", ["GOOD", "BAD"], PRE, POST)
    assert fit.weights["GOOD"] == pytest.approx(1.0, abs=1e-3)
    # SLSQP converges to a tolerance, not to machine zero.
    assert fit.pre_rmspe == pytest.approx(0.0, abs=1e-4)
    assert fit.att == pytest.approx(0.0, abs=1e-4)


def test_the_counterfactual_is_a_convex_combination():
    rng = np.random.default_rng(0)
    frame = panel(
        WA=list(rng.normal(100, 5, len(YEARS))),
        A=list(rng.normal(90, 5, len(YEARS))),
        B=list(rng.normal(110, 5, len(YEARS))),
        C=list(rng.normal(105, 5, len(YEARS))),
    )
    fit = fit_synthetic_control(frame, "WA", ["A", "B", "C"], PRE, POST)
    assert fit.weights.sum() == pytest.approx(1.0, abs=1e-6)
    assert (fit.weights >= 0).all(), "weights must be non-negative"


def test_weights_cannot_extrapolate_beyond_the_donors():
    """The simplex constraint forbids a synthetic control outside the donor range."""
    frame = panel(
        WA=[500.0] * len(YEARS),
        A=[100.0] * len(YEARS),
        B=[200.0] * len(YEARS),
    )
    fit = fit_synthetic_control(frame, "WA", ["A", "B"], PRE, POST)
    synth_pre = fit.synthetic.loc[PRE]
    assert synth_pre.max() <= 200.0 + 1e-6, "cannot exceed the largest donor"
    assert fit.pre_rmspe > 100, "and so it fits badly, which the gate should reveal"


def test_a_real_effect_is_recovered():
    """Treated tracks a donor exactly, then drops 40% after treatment."""
    base = [100 + 3 * i for i in range(len(YEARS))]
    treated = list(base)
    for k, y in enumerate(YEARS):
        if y in POST:
            treated[k] = base[k] * 0.6
    frame = panel(WA=treated, TWIN=base, OTHER=[80 + i for i in range(len(YEARS))])
    fit = fit_synthetic_control(frame, "WA", ["TWIN", "OTHER"], PRE, POST)
    assert fit.avoided_percent == pytest.approx(40.0, abs=0.5)
    assert fit.att < 0, "treated consumed less than the counterfactual"


def test_a_contaminated_donor_absorbs_the_effect():
    """The failure notebook 03 is built around.

    The contaminated donor is also the *closest* pre-treatment match, which is
    the realistic case: Oregon and Montana resemble Washington precisely
    because they share an industrial base, and that shared base is why the same
    shock hit them. The optimiser prefers the near neighbour, the neighbour
    then falls alongside the treated unit, and the effect vanishes into the
    counterfactual with no warning in the pre-treatment fit.
    """
    wiggle = [(-1) ** i * 4 for i in range(len(YEARS))]
    base = [100 + 3 * i for i in range(len(YEARS))]
    neighbour_path = [b + w for b, w in zip(base, wiggle, strict=True)]
    distant_path = [b - w for b, w in zip(base, wiggle, strict=True)]

    treated = [v * 0.6 if YEARS[k] in POST else v for k, v in enumerate(neighbour_path)]
    also_treated = list(treated)

    frame = panel(WA=treated, ALSO_TREATED=also_treated, CLEAN=distant_path)

    contaminated = fit_synthetic_control(frame, "WA", ["ALSO_TREATED", "CLEAN"], PRE, POST)
    honest = fit_synthetic_control(frame, "WA", ["CLEAN"], PRE, POST)

    assert contaminated.weights["ALSO_TREATED"] > 0.9, "the optimiser prefers the treated twin"
    assert abs(contaminated.avoided_percent) < 1, "and so reports essentially no effect"
    assert honest.avoided_percent > 30, "the clean pool still sees the drop"
    assert contaminated.pre_rmspe < honest.pre_rmspe, (
        "and the contaminated pool fits the baseline BETTER, which is what hides it"
    )


def test_indistinguishable_donors_make_the_weights_arbitrary():
    """A quieter hazard, found while writing these tests.

    When several donors track the treated unit equally well before treatment,
    the objective is flat and the optimiser has no basis to choose between
    them. It splits the weight. The pre-treatment fit is perfect either way,
    but the reporting-period answer depends entirely on a choice the data never
    made, so the estimate inherits variance the fit statistic cannot show.
    """
    base = [100 + 3 * i for i in range(len(YEARS))]
    rose = [v * 1.3 if YEARS[k] in POST else v for k, v in enumerate(base)]
    fell = [v * 0.7 if YEARS[k] in POST else v for k, v in enumerate(base)]

    frame = panel(WA=base, TWIN_UP=rose, TWIN_DOWN=fell)
    fit = fit_synthetic_control(frame, "WA", ["TWIN_UP", "TWIN_DOWN"], PRE, POST)
    assert fit.pre_rmspe == pytest.approx(0.0, abs=1e-4), "identical before treatment"

    # Which weights the optimiser lands on is a tie-break, not a finding, so
    # the property is tested directly instead: two different convex
    # combinations fit the baseline equally perfectly and disagree completely
    # about the reporting period. The baseline period cannot choose between
    # them, and no fit statistic computed on it ever will.
    pre_index, post_index = list(PRE), list(POST)
    for weights in ({"TWIN_UP": 1.0, "TWIN_DOWN": 0.0}, {"TWIN_UP": 0.0, "TWIN_DOWN": 1.0}):
        combination = sum(frame[donor] * w for donor, w in weights.items())
        pre_error = float(np.sqrt(((frame["WA"] - combination).loc[pre_index] ** 2).mean()))
        assert pre_error == pytest.approx(0.0, abs=1e-9), "both fit the baseline exactly"

    all_up = frame["TWIN_UP"].loc[post_index]
    all_down = frame["TWIN_DOWN"].loc[post_index]
    actual = frame["WA"].loc[post_index]
    saving_if_up = float((all_up - actual).sum() / all_up.sum() * 100)
    saving_if_down = float((all_down - actual).sum() / all_down.sum() * 100)
    assert saving_if_up > 20 and saving_if_down < -20, (
        "the same perfect baseline fit supports opposite conclusions"
    )


def test_rmspe_ratio_rises_with_a_real_effect():
    base = [100 + 3 * i for i in range(len(YEARS))]
    treated = [v * 0.5 if YEARS[k] in POST else v for k, v in enumerate(base)]
    frame = panel(WA=treated, TWIN=base, OTHER=[90 + 2 * i for i in range(len(YEARS))])
    fit = fit_synthetic_control(frame, "WA", ["TWIN", "OTHER"], PRE, POST)
    assert fit.rmspe_ratio > 10


def test_the_treated_unit_cannot_be_its_own_donor():
    frame = panel(WA=[100.0] * len(YEARS), A=[90.0] * len(YEARS))
    fit = fit_synthetic_control(frame, "WA", ["WA", "A"], PRE, POST)
    assert "WA" not in fit.weights.index


def test_no_donors_raises():
    frame = panel(WA=[100.0] * len(YEARS))
    with pytest.raises(ValueError, match="no donors"):
        fit_synthetic_control(frame, "WA", ["WA"], PRE, POST)


def test_missing_years_raise():
    frame = panel(WA=[100.0] * len(YEARS), A=[90.0] * len(YEARS))
    with pytest.raises(ValueError, match="missing years"):
        fit_synthetic_control(frame, "WA", ["A"], [1960, 1961], POST)


def test_gaps_cover_every_year_in_the_panel():
    frame = panel(WA=[100.0] * len(YEARS), A=[90.0] * len(YEARS), B=[120.0] * len(YEARS))
    fit = fit_synthetic_control(frame, "WA", ["A", "B"], PRE, POST)
    assert list(fit.gaps.index) == YEARS
