"""The second case's design is pre-registered, so the tests assert it.

Mirrors what `tests/test_panel.py` does for the first case. These do not check
that the analysis is correct. They check that the design recorded in ADR-0007
is the design the code uses, so that changing a registered decision requires
changing a test and noticing.
"""

from __future__ import annotations

import pandas as pd
import pytest

from mvbaseline.config import (
    EIA937_ANTICIPATION_YEARS,
    EIA937_BASELINE_END,
    EIA937_BASELINE_START,
    EIA937_CONTAMINATED_DONORS,
    EIA937_OUTCOME_MSN,
    EIA937_PER_CAPITA_MSN,
    EIA937_REPORTING_END,
    EIA937_REPORTING_START,
    EIA937_SECONDARY_OUTCOME_MSN,
    EIA937_TREATMENT_YEAR,
)
from mvbaseline.second_case import baseline_years_937, donor_pool_937, per_capita


def test_the_treatment_year_is_the_conservation_date_not_the_renewable_one():
    """2012 is the first renewable milestone. Conservation binds from 2010.

    The original plan (PLAN.md in commit 17d69c7) said 2012. Using it would have put two treated years
    inside the baseline, which is the same class of error the first case had
    to correct when it started from 1999 instead of 2001.
    """
    assert EIA937_TREATMENT_YEAR == 2010


def test_the_anticipation_window_covers_passage_to_obligation():
    """Passed November 2006, binding January 2010, so the gap is withheld."""
    assert EIA937_ANTICIPATION_YEARS == (2007, 2008, 2009)
    assert min(EIA937_ANTICIPATION_YEARS) == EIA937_BASELINE_END + 1
    assert max(EIA937_ANTICIPATION_YEARS) == EIA937_TREATMENT_YEAR - 1


def test_the_periods_do_not_overlap_and_leave_no_year_double_counted():
    baseline = set(baseline_years_937())
    reporting = set(range(EIA937_REPORTING_START, EIA937_REPORTING_END + 1))
    anticipation = set(EIA937_ANTICIPATION_YEARS)
    assert baseline.isdisjoint(reporting)
    assert baseline.isdisjoint(anticipation)
    assert reporting.isdisjoint(anticipation)
    assert max(baseline) < min(anticipation) < max(anticipation) < min(reporting)


def test_the_baseline_is_seventeen_years_and_excludes_nothing_inside_itself():
    years = baseline_years_937()
    assert years == list(range(EIA937_BASELINE_START, EIA937_BASELINE_END + 1))
    assert len(years) == 17


def test_the_reporting_period_is_fifteen_years():
    assert EIA937_REPORTING_END - EIA937_REPORTING_START + 1 == 15


def test_the_donor_pool_excludes_every_registered_eers_state():
    frame = pd.DataFrame({"state": ["WA", "US", "DC", "AL", "CA", "OR", "TX", "ID", "MT"]})
    pool = donor_pool_937(frame)
    for state in ("CA", "OR", "TX"):
        assert state not in pool, f"{state} has an EERS and must not be a donor"
    for state in ("WA", "US", "DC"):
        assert state not in pool, f"{state} is a structural exclusion"
    assert set(pool) == {"AL", "ID", "MT"}


def test_later_eers_adopters_are_excluded_too():
    """A donor treated part way through is worse than one treated throughout."""
    for state in ("OR", "NH", "NJ", "VA"):
        assert state in EIA937_CONTAMINATED_DONORS


def test_washington_is_never_its_own_donor():
    frame = pd.DataFrame({"state": ["WA", "AL", "ID"]})
    assert "WA" not in donor_pool_937(frame)


def test_the_registered_pool_has_twenty_two_states():
    every = [
        "AL",
        "AK",
        "AZ",
        "AR",
        "CA",
        "CO",
        "CT",
        "DE",
        "FL",
        "GA",
        "HI",
        "ID",
        "IL",
        "IN",
        "IA",
        "KS",
        "KY",
        "LA",
        "ME",
        "MD",
        "MA",
        "MI",
        "MN",
        "MS",
        "MO",
        "MT",
        "NE",
        "NV",
        "NH",
        "NJ",
        "NM",
        "NY",
        "NC",
        "ND",
        "OH",
        "OK",
        "OR",
        "PA",
        "RI",
        "SC",
        "SD",
        "TN",
        "TX",
        "UT",
        "VT",
        "VA",
        "WA",
        "WV",
        "WI",
        "WY",
        "DC",
        "US",
    ]
    pool = donor_pool_937(pd.DataFrame({"state": every}))
    assert len(pool) == 22
    assert pool == sorted(pool), "the pool is returned in a stable order"


def test_the_outcomes_are_the_registered_ones_and_are_not_industrial():
    """Total or industrial electricity would put the first case's treatment
    inside the second case's baseline."""
    assert EIA937_OUTCOME_MSN == "ESRCB"
    assert EIA937_SECONDARY_OUTCOME_MSN == "ESCCB"
    assert "ESICB" not in (EIA937_OUTCOME_MSN, EIA937_SECONDARY_OUTCOME_MSN)
    assert EIA937_PER_CAPITA_MSN == "TPOPP"


def test_per_capita_divides_and_keeps_the_shape():
    numerator = pd.DataFrame(
        {"WA": [200.0, 220.0], "AL": [100.0, 100.0]},
        index=pd.Index([2000, 2001], name="year"),
    )
    denominator = pd.DataFrame(
        {"WA": [10.0, 11.0], "AL": [5.0, 5.0]},
        index=pd.Index([2000, 2001], name="year"),
    )
    result = per_capita(numerator, denominator)
    assert result.loc[2000, "WA"] == pytest.approx(20.0)
    assert result.loc[2001, "WA"] == pytest.approx(20.0), (
        "consumption rising in step with population is flat per capita"
    )
    assert list(result.columns) == ["WA", "AL"]
    assert list(result.index) == [2000, 2001]


def test_per_capita_rejects_a_mismatched_denominator():
    numerator = pd.DataFrame({"WA": [1.0]}, index=pd.Index([2000], name="year"))
    denominator = pd.DataFrame({"AL": [1.0]}, index=pd.Index([2000], name="year"))
    with pytest.raises(ValueError, match="missing"):
        per_capita(numerator, denominator)


def test_per_capita_rejects_a_zero_denominator():
    numerator = pd.DataFrame({"WA": [1.0]}, index=pd.Index([2000], name="year"))
    denominator = pd.DataFrame({"WA": [0.0]}, index=pd.Index([2000], name="year"))
    with pytest.raises(ValueError, match="non-positive"):
        per_capita(numerator, denominator)


def test_utility_level_groups_are_frozen_disjoint_and_sized_as_registered():
    """ADR-0009 stage 2 froze these before any sales figure was read."""
    from mvbaseline.config import (
        EIA937_UTILITY_BASELINE_START,
        EIA937_UTILITY_COMPARISON,
        EIA937_UTILITY_TREATED,
    )

    assert len(EIA937_UTILITY_TREATED) == 16
    assert len(EIA937_UTILITY_COMPARISON) == 15
    assert not set(EIA937_UTILITY_TREATED) & set(EIA937_UTILITY_COMPARISON)
    assert EIA937_UTILITY_BASELINE_START == 1990
    assert len(EIA937_UTILITY_COMPARISON) >= 5  # the stopping rule
