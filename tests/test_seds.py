"""SEDS reshaping, and a regression test for the double-counting trap that the
exploratory notebook this project replaces fell into."""

from __future__ import annotations

import pandas as pd
import pytest

from mvbaseline.seds import SECTOR_TOTALS, select_series


@pytest.fixture
def seds() -> pd.DataFrame:
    """Two states, two years, one published total and two of its components.

    TEICB is the industrial total. ESICB (electricity) and NGICB (natural gas)
    are components of it, so summing all three triple counts.
    """
    rows = [
        ("WA", "TEICB", 2000, 500.0),
        ("WA", "ESICB", 2000, 300.0),
        ("WA", "NGICB", 2000, 200.0),
        ("WA", "TEICB", 2001, 400.0),
        ("WA", "ESICB", 2001, 150.0),
        ("WA", "NGICB", 2001, 250.0),
        ("TX", "TEICB", 2000, 900.0),
        ("TX", "ESICB", 2000, 400.0),
        ("TX", "NGICB", 2000, 500.0),
        ("TX", "TEICB", 2001, 950.0),
        ("TX", "ESICB", 2001, 420.0),
        ("TX", "NGICB", 2001, 530.0),
    ]
    return pd.DataFrame(rows, columns=["state", "msn", "year", "value"])


def test_select_series_returns_one_code_only(seds):
    out = select_series(seds, "ESICB")
    assert len(out) == 4
    assert set(out.columns) == {"state", "year", "value"}
    assert out.loc[(out["state"] == "WA") & (out["year"] == 2001), "value"].iloc[0] == 150.0


def test_select_series_rejects_an_unknown_code(seds):
    with pytest.raises(ValueError, match="not in SEDS"):
        select_series(seds, "NOPE")


def test_summing_every_icb_code_double_counts(seds):
    """The bug this module exists to prevent.

    The exploratory notebook summed every MSN ending in ICB, which adds the
    published total to its own components. Against the real data that inflated
    Washington's 2000 industrial energy by 4.17x. Here the fixture is
    constructed so the inflation is exactly 2x, and `select_series` is shown
    not to do it.
    """
    wa2000 = seds[(seds["state"] == "WA") & (seds["year"] == 2000)]
    published_total = wa2000.loc[wa2000["msn"] == "TEICB", "value"].iloc[0]
    naive_sum = wa2000.loc[wa2000["msn"].str.endswith("ICB"), "value"].sum()

    assert published_total == 500.0
    assert naive_sum == 1000.0
    assert naive_sum == pytest.approx(2 * published_total)

    honest = select_series(seds, "TEICB")
    got = honest.loc[(honest["state"] == "WA") & (honest["year"] == 2000), "value"].iloc[0]
    assert got == published_total


def test_sector_totals_are_named_so_components_are_not_mistaken_for_them():
    assert SECTOR_TOTALS["TEICB"] == "Industrial"
    assert "ESICB" not in SECTOR_TOTALS, "ESICB is a component, not a sector total"
