"""The donor pool and the study periods are where this study could most
easily fool itself, so they are tested against hand-built fixtures rather than
checked by eye in a notebook."""

from __future__ import annotations

import pandas as pd
import pytest

from mvbaseline.config import ANTICIPATION_YEARS, CONTAMINATED_DONORS, TREATMENT_YEAR
from mvbaseline.panel import balanced_panel, baseline_years, donor_pool, is_treated


@pytest.fixture
def series() -> pd.DataFrame:
    states = ["WA", "OR", "MT", "CA", "TX", "OH", "US", "DC"]
    rows = [
        {"state": s, "year": y, "value": float(i * 10 + y)}
        for i, s in enumerate(states)
        for y in range(1998, 2003)
    ]
    return pd.DataFrame(rows)


def test_donor_pool_excludes_the_treated_unit(series):
    assert "WA" not in donor_pool(series)


def test_donor_pool_excludes_states_hit_by_the_same_shock(series):
    pool = donor_pool(series)
    for contaminated in ("OR", "MT", "CA"):
        assert contaminated not in pool, f"{contaminated} was also treated in 2001"


def test_donor_pool_excludes_national_aggregate_and_district(series):
    pool = donor_pool(series)
    assert "US" not in pool
    assert "DC" not in pool


def test_donor_pool_keeps_untreated_states(series):
    pool = donor_pool(series)
    assert "TX" in pool
    assert "OH" in pool


def test_contaminated_pool_is_available_for_the_comparison(series):
    """03_donor_pool fits both pools, so an empty exclusion list must work."""
    pool = donor_pool(series, exclude=())
    assert "OR" in pool
    assert "MT" in pool
    assert "WA" not in pool, "the treated unit is never its own donor"


def test_baseline_years_drop_the_anticipation_year():
    years = baseline_years(start=1996, end=1999, anticipation=(1999,))
    assert years == [1996, 1997, 1998]


def test_baseline_years_use_the_configured_anticipation_window():
    years = baseline_years()
    for y in ANTICIPATION_YEARS:
        assert y not in years, "2000 is partially treated and must not fit the baseline"


def test_treatment_year_is_2001_not_1999():
    """The shutdown was December 2000 into 2001. 1999 was a 5% increase."""
    assert TREATMENT_YEAR == 2001
    assert not is_treated(2000)
    assert is_treated(2001)


def test_contaminated_donor_list_covers_the_smelter_states():
    for state in ("OR", "MT"):
        assert state in CONTAMINATED_DONORS


def test_balanced_panel_rejects_a_hole(series):
    holed = series.drop(series.index[3])
    with pytest.raises(ValueError, match="not balanced"):
        balanced_panel(holed, ["WA", "TX"], range(1998, 2003))


def test_balanced_panel_returns_every_requested_cell(series):
    out = balanced_panel(series, ["TX", "OH"], range(1998, 2003))
    assert len(out) == 2 * 5
    assert set(out["state"]) == {"TX", "OH"}
