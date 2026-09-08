"""The deemed-savings calculation, checked against hand arithmetic."""

from __future__ import annotations

import pytest

from mvbaseline.engineering import (
    BTU_PER_KWH,
    WASHINGTON_SMELTERS,
    Smelter,
    annual_load_billion_btu,
    engineering_nra,
)


def test_annual_load_matches_hand_arithmetic():
    """One million tonnes at 15 MWh per tonne is 15 TWh, or 51,180 billion Btu."""
    got = annual_load_billion_btu(1_000_000, 15_000)
    assert got == pytest.approx(1_000_000 * 15_000 * BTU_PER_KWH / 1e9)
    assert got == pytest.approx(51_180.0, rel=1e-9)


def test_annual_load_scales_linearly_in_both_inputs():
    base = annual_load_billion_btu(100_000, 15_000)
    assert annual_load_billion_btu(200_000, 15_000) == pytest.approx(2 * base)
    assert annual_load_billion_btu(100_000, 30_000) == pytest.approx(2 * base)


@pytest.mark.parametrize(("capacity", "kwh"), [(0, 15_000), (-1, 15_000), (100, 0), (100, -5)])
def test_non_positive_inputs_raise(capacity, kwh):
    with pytest.raises(ValueError, match="positive"):
        annual_load_billion_btu(capacity, kwh)


def test_the_inventory_covers_the_six_washington_smelters():
    assert len(WASHINGTON_SMELTERS) == 6
    cities = {s.city for s in WASHINGTON_SMELTERS}
    assert {"Ferndale", "Spokane", "Longview", "Goldendale", "Malaga", "Vancouver"} == cities
    for s in WASHINGTON_SMELTERS:
        assert s.capacity_tonnes > 0
        assert s.source_note, f"{s.name} needs a source note so the input can be challenged"


def test_total_capacity_is_about_one_million_tonnes():
    total = sum(s.capacity_tonnes for s in WASHINGTON_SMELTERS)
    assert 1_000_000 < total < 1_150_000


def test_the_estimate_is_a_range_not_a_point():
    est = engineering_nra()
    assert est.low_billion_btu < est.central_billion_btu < est.high_billion_btu


def test_utilisation_scales_the_estimate_down():
    full = engineering_nra()
    partial = engineering_nra(capacity_utilisation=0.5)
    assert partial.low_billion_btu == pytest.approx(full.low_billion_btu * 0.5)
    assert partial.capacity_tonnes == pytest.approx(full.capacity_tonnes * 0.5)


@pytest.mark.parametrize("utilisation", [0.0, -0.2, 1.5])
def test_impossible_utilisation_raises(utilisation):
    with pytest.raises(ValueError, match="capacity_utilisation"):
        engineering_nra(capacity_utilisation=utilisation)


def test_malformed_energy_range_raises():
    with pytest.raises(ValueError, match="specific_energy_range"):
        engineering_nra(specific_energy_range=(17_000, 13_000))


def test_share_of_an_observed_change_is_a_percentage_range():
    est = engineering_nra()
    low, high = est.share_of(est.central_billion_btu)
    assert low < 100 < high, "the central estimate should straddle its own bounds"


def test_share_above_100_flags_an_over_credit():
    """If the deemed estimate exceeds the observed fall, the credit is too big."""
    est = engineering_nra(smelters=(Smelter("test", "nowhere", 1_000_000, "fixture"),))
    low, high = est.share_of(10_000.0)
    assert low > 100 and high > 100
