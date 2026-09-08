"""A bottom-up engineering estimate of the load the smelters took with them.

IPMVP classifies a permanent change in a static factor, such as equipment
leaving a facility, as a **non-routine adjustment**. Standard practice computes
one by engineering calculation rather than by regression: capacity multiplied
by a specific energy consumption, not a counterfactual fitted to history.

That makes this the *deemed* savings estimate, and the statistical estimates in
notebooks `04` through `06` are the *measured* ones. Comparing them is the
oldest sanity check in M&V, and it is worth more here than usual: it is the one
number in the project that does not depend on a donor pool, a trend
extrapolation, or any assumption about what Washington would have done.

Everything here is an assumption with a citation, and the output is a **range**
rather than a point. Deemed savings that arrive without their assumption
interval are not evidence, they are a number.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Btu per kilowatt hour. Exact by definition of the international table Btu,
#: to four figures.
BTU_PER_KWH = 3412.0

#: Short tons to metric tonnes, for sources that report US tons.
TONNES_PER_SHORT_TON = 0.907185

#: Plausible range of specific energy consumption for primary aluminium
#: smelting, kilowatt hours per tonne of aluminium. Modern efficient plants sit
#: near the bottom, older plants near the top. The Pacific Northwest smelters
#: were built between the 1940s and 1950s and were among the older stock in
#: 2000, so the upper half of this range is the more likely one. Sources:
#: International Aluminium Institute energy intensity statistics; general
#: engineering references quoting 13 to 15 MWh per tonne for current practice
#: and about 15 to 17 for older lines.
SPECIFIC_ENERGY_KWH_PER_TONNE = (13_000.0, 17_000.0)


@dataclass(frozen=True)
class Smelter:
    """One primary aluminium smelter and its nameplate capacity.

    Attributes:
        name: plant name as commonly cited.
        city: location within Washington.
        capacity_tonnes: annual nameplate capacity in metric tonnes.
        source_note: where the figure came from and any unit conversion
            applied, so a reader can challenge the input rather than the
            arithmetic.
    """

    name: str
    city: str
    capacity_tonnes: float
    source_note: str


#: The six Washington primary aluminium smelters operating into 2000. Capacity
#: is nameplate, not actual output, which matters: see `capacity_utilisation`
#: in `engineering_nra`.
WASHINGTON_SMELTERS: tuple[Smelter, ...] = (
    Smelter("Intalco Works", "Ferndale", 278_000, "commonly cited as 278,000 tonnes"),
    Smelter("Kaiser Mead", "Spokane", 200_000, "200,000 tonnes, eight lines of 25,000"),
    Smelter(
        "Longview Aluminum",
        "Longview",
        188_656 * TONNES_PER_SHORT_TON,
        "188,656 US tons cited, converted to tonnes",
    ),
    Smelter("Goldendale Aluminum", "Goldendale", 168_000, "over 168,000 tonnes cited"),
    Smelter(
        "Alcoa Wenatchee Works", "Malaga", 146_000, "146,000 tonnes per WA Department of Ecology"
    ),
    Smelter(
        "Vanalco",
        "Vancouver",
        115_000 * TONNES_PER_SHORT_TON,
        "about 115,000 US tons cited, converted to tonnes",
    ),
)


@dataclass(frozen=True)
class EngineeringEstimate:
    """A deemed load estimate carrying its assumption range.

    Attributes:
        capacity_tonnes: total capacity credited, after any utilisation factor.
        low_billion_btu: annual load at the efficient end of the specific
            energy range.
        high_billion_btu: annual load at the inefficient end.
        central_billion_btu: midpoint, reported only as a convenience and never
            without the bounds.
    """

    capacity_tonnes: float
    low_billion_btu: float
    high_billion_btu: float

    @property
    def central_billion_btu(self) -> float:
        return (self.low_billion_btu + self.high_billion_btu) / 2

    def share_of(self, observed_billion_btu: float) -> tuple[float, float]:
        """What fraction of an observed change this estimate could explain.

        Returns:
            `(low, high)` percentages. Above 100 means the engineering estimate
            exceeds the observed change, which would mean the smelters cannot
            all have been running at the credited rate.
        """
        return (
            self.low_billion_btu / observed_billion_btu * 100,
            self.high_billion_btu / observed_billion_btu * 100,
        )


def annual_load_billion_btu(capacity_tonnes: float, kwh_per_tonne: float) -> float:
    """Annual electricity for a given smelting capacity, in billion Btu.

    Args:
        capacity_tonnes: aluminium produced per year, metric tonnes.
        kwh_per_tonne: specific energy consumption.

    Raises:
        ValueError: either input is not positive.
    """
    if capacity_tonnes <= 0 or kwh_per_tonne <= 0:
        raise ValueError("capacity and specific energy must both be positive")
    kwh = capacity_tonnes * kwh_per_tonne
    return kwh * BTU_PER_KWH / 1e9


def engineering_nra(
    smelters: tuple[Smelter, ...] = WASHINGTON_SMELTERS,
    *,
    capacity_utilisation: float = 1.0,
    specific_energy_range: tuple[float, float] = SPECIFIC_ENERGY_KWH_PER_TONNE,
) -> EngineeringEstimate:
    """The non-routine adjustment for the smelters leaving, as a range.

    Args:
        smelters: the inventory to credit.
        capacity_utilisation: fraction of nameplate actually running before the
            curtailment. Nameplate overstates real output, and Washington's
            2000 consumption was already 10% below 1999 as curtailment began,
            so values below 1.0 are the realistic case.
        specific_energy_range: `(low, high)` kilowatt hours per tonne.

    Raises:
        ValueError: utilisation outside (0, 1], or a malformed energy range.
    """
    if not 0 < capacity_utilisation <= 1:
        raise ValueError("capacity_utilisation must be in (0, 1]")
    low_kwh, high_kwh = specific_energy_range
    if not 0 < low_kwh <= high_kwh:
        raise ValueError("specific_energy_range must be positive and ordered")

    capacity = sum(s.capacity_tonnes for s in smelters) * capacity_utilisation
    return EngineeringEstimate(
        capacity_tonnes=capacity,
        low_billion_btu=annual_load_billion_btu(capacity, low_kwh),
        high_billion_btu=annual_load_billion_btu(capacity, high_kwh),
    )
