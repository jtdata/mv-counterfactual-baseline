import numpy as np
import pandas as pd
import pytest

from mvbaseline.levers import paired_shifts, shifts_from, summarise_shifts


def test_shifts_are_absolute_distances_from_the_default():
    assert shifts_from(40.0, [30.0, 45.0, 40.0]).tolist() == [10.0, 5.0, 0.0]


def test_summary_is_median_and_largest_not_range():
    row = summarise_shifts("lever", "default", [1.0, 2.0, 9.0])
    assert row["median shift"] == 2.0
    assert row["largest shift"] == 9.0
    assert row["alternatives"] == 3


def test_more_alternatives_do_not_inflate_the_median():
    """A range grows with the number of alternatives; the median shift does not."""
    rng = np.random.default_rng(0)
    few = summarise_shifts("few", "d", np.abs(rng.normal(0, 1, 3)))
    many = summarise_shifts("many", "d", np.abs(rng.normal(0, 1, 3000)))
    assert many["largest shift"] > few["largest shift"]
    assert many["median shift"] == pytest.approx(0.674, abs=0.05)


def test_paired_shifts_do_not_cancel_opposite_movements():
    """Averaging first would report zero here; estimator by estimator it is ten."""
    default = pd.Series({"a": 40.0, "b": 40.0})
    variant = pd.Series({"a": 50.0, "b": 30.0})
    assert variant.mean() - default.mean() == 0.0
    assert paired_shifts(default, variant).tolist() == [10.0, 10.0]


def test_paired_shifts_compare_only_shared_estimators():
    default = pd.Series({"a": 1.0, "b": 2.0})
    variant = pd.Series({"b": 5.0, "c": 9.0})
    assert paired_shifts(default, variant).tolist() == [3.0]
    with pytest.raises(ValueError):
        paired_shifts(pd.Series({"a": 1.0}), pd.Series({"z": 1.0}))


def test_empty_and_non_finite_are_refused():
    with pytest.raises(ValueError, match="no alternatives"):
        summarise_shifts("x", "d", [])
    with pytest.raises(ValueError, match="non-finite"):
        summarise_shifts("x", "d", [1.0, np.nan])
