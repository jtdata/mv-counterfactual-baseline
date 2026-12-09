"""Inference for a design with one treated unit.

Conventional standard errors do not apply here and the reason is not
technical fussiness. A standard error describes sampling variability in an
estimate computed from many units. There is one treated unit, it was not
sampled, and the uncertainty that matters is whether a gap this large would
have appeared anyway.

Abadie's answer is permutation. Apply the identical procedure to every
untreated unit in turn, pretending each was treated, and compare the treated
unit's test statistic against the distribution that produces. If forty units
give forty numbers and the real one is the largest, the probability of that
happening by chance under the null of no effect is 1/40. That is a p-value
with a clear meaning, and it degrades gracefully: with 39 donors the smallest
attainable p-value is 0.025, and no amount of computation makes it smaller.

Three functions here, matching the three checks the repo's rules demand before
any estimate ships:

* `placebo_in_space` refits for every donor and returns the distribution.
* `permutation_p_value` reads the treated unit's rank off that distribution.
* `backdate` moves the treatment date into the baseline period and asks
  whether the method invents an effect where none happened.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import pandas as pd

from mvbaseline.synth import SyntheticControlResult, fit_synthetic_control

#: Default pre-fit multiples at which the placebo distribution is filtered.
#: Abadie's applications report several rather than one, because the choice is
#: arbitrary and the p-value moves with it. Reporting the whole ladder is the
#: honest alternative to picking the rung that gives the nicest answer.
CREDIBILITY_MULTIPLES = (20.0, 5.0, 2.0)

Fitter = Callable[[str, Sequence[str]], SyntheticControlResult]


def placebo_in_space(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
    *,
    fitter: Fitter | None = None,
) -> pd.DataFrame:
    """Refit the estimator with each donor standing in as the treated unit.

    The treated unit is excluded from every placebo's donor pool. Leaving it in
    would let a genuinely treated state help build an untreated state's
    counterfactual, which inflates that placebo's post-period gap and makes the
    real effect look less exceptional than it is.

    Args:
        outcome: year by unit matrix.
        treated: the genuinely treated unit, fitted first.
        donors: the donor pool. Each is fitted in turn as a placebo.
        pre_years: baseline period.
        post_years: reporting period.
        fitter: optional `(unit, donor_pool) -> SyntheticControlResult`, so a
            caller can substitute the predictor-based estimator. Defaults to
            the outcome-path fit used in notebook `03`.

    Returns:
        One row per unit, indexed by unit, with `pre_rmspe`, `post_rmspe`,
        `rmspe_ratio`, `avoided_percent` and `is_treated`. Units whose fit
        raises are omitted and are not silently counted as zero effect.
    """
    donors = [d for d in donors if d != treated]
    if fitter is None:

        def fitter(unit: str, pool: Sequence[str]) -> SyntheticControlResult:
            return fit_synthetic_control(outcome, unit, pool, pre_years, post_years)

    records = []
    for unit in [treated, *donors]:
        pool = [d for d in donors if d != unit] if unit != treated else list(donors)
        try:
            fitted = fitter(unit, pool)
        except ValueError:
            continue
        records.append(
            {
                "unit": unit,
                "pre_rmspe": fitted.pre_rmspe,
                "post_rmspe": fitted.post_rmspe,
                "rmspe_ratio": fitted.rmspe_ratio,
                "avoided_percent": fitted.avoided_percent,
                "is_treated": unit == treated,
            }
        )
    return pd.DataFrame(records).set_index("unit")


def placebo_for_estimator(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
    estimator: Callable,
) -> pd.DataFrame:
    """`placebo_in_space` for any estimator in `mvbaseline.estimators`.

    `estimator` takes `(outcome, treated, donors, pre_years, post_years)` and
    returns an object with `pre_rmspe`, `post_rmspe`, `rmspe_ratio` and
    `avoided_percent`, which every `EstimatorResult` has. The treated unit is
    excluded from every placebo's donor pool, exactly as in `placebo_in_space`.
    """

    def fitter(unit: str, pool: Sequence[str]):
        return estimator(outcome, unit, pool, pre_years, post_years)

    return placebo_in_space(outcome, treated, donors, pre_years, post_years, fitter=fitter)


@dataclass(frozen=True)
class PermutationResult:
    """The permutation test, with the arithmetic left visible.

    Attributes:
        statistic: the treated unit's value of the test statistic.
        rank: its rank among all retained units, 1 being the most extreme.
        n_units: units retained after any credibility filtering.
        p_value: `rank / n_units`.
        smallest_attainable: `1 / n_units`, the floor imposed by how many
            control units exist. Reported so nobody reads a p-value of 0.025
            as a knife-edge result when it is simply the minimum available.
    """

    statistic: float
    rank: int
    n_units: int
    p_value: float
    smallest_attainable: float


def permutation_p_value(placebos: pd.DataFrame, column: str = "rmspe_ratio") -> PermutationResult:
    """Rank the treated unit against the placebo distribution.

    The statistic is one-sided and larger is more extreme, which suits the
    RMSPE ratio: a unit whose reporting period departs from its own baseline
    fit by more than any other unit is the signature of an effect.

    Args:
        placebos: output of `placebo_in_space`, containing `is_treated`.
        column: the test statistic.

    Returns:
        A `PermutationResult`.

    Raises:
        ValueError: no treated row, or more than one.
    """
    flagged = placebos.index[placebos["is_treated"]]
    if len(flagged) != 1:
        raise ValueError(f"expected exactly one treated unit, found {list(flagged)}")
    statistic = float(placebos.loc[flagged[0], column])
    n_units = len(placebos)
    rank = int((placebos[column] >= statistic).sum())
    return PermutationResult(
        statistic=statistic,
        rank=rank,
        n_units=n_units,
        p_value=rank / n_units,
        smallest_attainable=1 / n_units,
    )


def filter_on_pre_fit(
    placebos: pd.DataFrame, multiple: float, *, column: str = "pre_rmspe"
) -> pd.DataFrame:
    """Drop placebos that never fitted their own baseline in the first place.

    A placebo state the method cannot track before its pretend treatment will
    also fail to track it afterwards, producing a large ratio that reflects a
    bad fit rather than an effect. Abadie's applications discard these, keeping
    units whose pre-treatment error is within some multiple of the treated
    unit's.

    The filter cuts both ways and that is why the multiple has to be declared
    rather than chosen. Tightening it removes badly fitted placebos, which
    usually helps the treated unit's rank. Report the ladder in
    `CREDIBILITY_MULTIPLES`, not one rung.

    Args:
        placebos: output of `placebo_in_space`.
        multiple: keep units whose `column` is at most this times the treated
            unit's.
        column: the fit statistic to filter on.

    Returns:
        The filtered frame, always retaining the treated unit.

    Raises:
        ValueError: `multiple` is not positive.
    """
    if multiple <= 0:
        raise ValueError("multiple must be positive")
    treated_value = float(placebos.loc[placebos["is_treated"], column].iloc[0])
    keep = (placebos[column] <= treated_value * multiple) | placebos["is_treated"]
    return placebos.loc[keep]


def backdate(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    fake_treatment_year: int,
    *,
    real_baseline_start: int,
    real_treatment_year: int,
    anticipation_years: Sequence[int] = (),
    reporting_length: int | None = None,
) -> SyntheticControlResult:
    """Refit as though treatment had happened earlier, using untreated data only.

    A placebo in time. The estimator is given a baseline running up to
    `fake_treatment_year` and a reporting period that ends before the real
    intervention, including its anticipation window. Nothing happened in that
    window, so a well-behaved method should report approximately nothing. A
    large gap means the method manufactures effects out of ordinary
    fluctuation, and the real estimate cannot be read at face value.

    Args:
        outcome: year by unit matrix.
        treated: the treated unit.
        donors: the donor pool.
        fake_treatment_year: the pretend intervention year.
        real_baseline_start: first year of the genuine baseline.
        real_treatment_year: the genuine intervention year, used to cut the
            fake reporting period short.
        anticipation_years: genuine anticipation years, also excluded.
        reporting_length: how many years the fake reporting period should run.
            Defaults to everything available before the real intervention.

    Returns:
        A `SyntheticControlResult` for the backdated fit.

    Raises:
        ValueError: the fake treatment year leaves no baseline or no reporting
            period clear of the real intervention.
    """
    forbidden = set(anticipation_years) | {real_treatment_year}
    first_forbidden = min(forbidden)

    fake_pre = [y for y in outcome.index if real_baseline_start <= y < fake_treatment_year]
    fake_post = [y for y in outcome.index if fake_treatment_year <= y < first_forbidden]
    if reporting_length is not None:
        fake_post = fake_post[:reporting_length]
    if len(fake_pre) < 2:
        raise ValueError(
            f"backdating to {fake_treatment_year} leaves {len(fake_pre)} baseline years"
        )
    if not fake_post:
        raise ValueError(
            f"backdating to {fake_treatment_year} leaves no reporting years before "
            f"{first_forbidden}"
        )
    return fit_synthetic_control(outcome, treated, donors, fake_pre, fake_post)


def gap_distribution(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
) -> pd.DataFrame:
    """Year-by-year gaps for the treated unit and every placebo.

    Feeds the spaghetti chart that is the standard visual for this method: the
    treated unit's gap drawn against every placebo's, so a reader can judge by
    eye whether the treated path leaves the crowd.

    Returns:
        A year by unit frame of gaps in the outcome's own units.
    """
    donors = [d for d in donors if d != treated]
    columns: dict[str, pd.Series] = {}
    for unit in [treated, *donors]:
        pool = [d for d in donors if d != unit] if unit != treated else list(donors)
        try:
            fitted = fit_synthetic_control(outcome, unit, pool, pre_years, post_years)
        except ValueError:
            continue
        columns[unit] = fitted.gaps
    return pd.DataFrame(columns)


def scaled_gap_distribution(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
) -> pd.DataFrame:
    """`gap_distribution`, with each unit's gaps divided by its own baseline level.

    States differ in industrial electricity by two orders of magnitude, so raw
    gaps put Texas and Rhode Island on incomparable scales and the chart
    becomes a plot of state size. Dividing by each unit's own baseline mean
    makes the vertical axis a proportional gap, which is what the comparison
    is actually about.
    """
    gaps = gap_distribution(outcome, treated, donors, pre_years, post_years)
    levels = outcome.loc[list(pre_years), gaps.columns].mean()
    return gaps.div(levels, axis=1) * 100


def add_signed_ratio(placebos: pd.DataFrame) -> pd.DataFrame:
    """Copy of `placebos` with `signed_ratio`: the RMSPE ratio, negative where use rose.

    The one-sided statistic ADR-0006 registers from notebook `07` on: a unit
    whose consumption rose against its counterfactual cannot outrank one whose
    consumption fell.
    """
    out = placebos.copy()
    out["signed_ratio"] = out["rmspe_ratio"].where(out["avoided_percent"] > 0, -out["rmspe_ratio"])
    return out


def variant_row(label: str, placebos: pd.DataFrame, registered: str = "rmspe_ratio") -> dict:
    """One line of a variant-inference table: the estimate and its two tests.

    `registered` names the statistic registered for the notebook, and the rank
    on avoided energy use is reported beside it as diagnosis.
    """
    treated = placebos.index[placebos["is_treated"]]
    if len(treated) != 1:
        raise ValueError(f"expected exactly one treated unit, found {list(treated)}")
    registered_test = permutation_p_value(placebos, registered)
    effect_test = permutation_p_value(placebos, "avoided_percent")
    return {
        "variant": label,
        "avoided %": float(placebos.loc[treated[0], "avoided_percent"]),
        "registered rank": registered_test.rank,
        "units": registered_test.n_units,
        "registered p": registered_test.p_value,
        "p on avoided %": effect_test.p_value,
        "floor": registered_test.smallest_attainable,
    }


def single_comparator_placebos(
    outcome: pd.DataFrame,
    treated: str,
    comparators: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
    estimator: Callable,
    *,
    signed: bool = False,
) -> pd.DataFrame:
    """Placebo inference for every single-comparator estimate.

    For each comparator `c`, the treated unit is compared with `c` alone, and
    so is every other comparator in turn, giving a placebo distribution for
    that one comparison. The treated unit never serves as anyone's comparator.

    With `signed=True` the registered statistic is the signed RMSPE ratio
    (ADR-0006), as from notebook `07` on; otherwise the unsigned ratio.

    Returns:
        One row per comparator, indexed by comparator, from `variant_row`.
    """
    rows = []
    for comparator in comparators:
        records = []
        for unit in [treated, *[u for u in comparators if u != comparator]]:
            fitted = estimator(outcome, unit, [comparator], pre_years, post_years)
            records.append(
                {
                    "unit": unit,
                    "pre_rmspe": fitted.pre_rmspe,
                    "post_rmspe": fitted.post_rmspe,
                    "rmspe_ratio": fitted.rmspe_ratio,
                    "avoided_percent": fitted.avoided_percent,
                    "is_treated": unit == treated,
                }
            )
        placebos = pd.DataFrame(records).set_index("unit")
        if signed:
            rows.append(variant_row(comparator, add_signed_ratio(placebos), "signed_ratio"))
        else:
            rows.append(variant_row(comparator, placebos))
    return pd.DataFrame(rows).set_index("variant").rename_axis("comparator")
