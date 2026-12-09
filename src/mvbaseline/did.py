"""Difference in differences: the counterfactual as a comparison group.

Notebook `03` built Washington's baseline as a weighted average of donors.
This module builds it the other way round, from one comparator or from an
unweighted average of many, which is what a difference-in-differences design
does and what most M&V comparison-group work does in practice.

The point of putting the two side by side is that difference in differences
makes its assumption unusually visible. It needs the comparison group's change
to be what the treated unit's change would have been absent treatment, the
parallel trends assumption. That is untestable over the reporting period by
construction, so the design leans on the baseline period to make it plausible
and on the analyst to choose a comparator honestly.

**Sign convention.** As everywhere in this project, avoided energy use is
positive when less energy was consumed than the counterfactual predicted. The
raw regression coefficients are reported in logs, where a reduction is
negative, and converted where the two appear together.

**No standard errors are printed anywhere in this module.** With one treated
unit there is nothing to cluster on, and a conventional standard error computed
across 39 controls and one treated state answers a question nobody asked. The
honest route is permutation, which notebook `05` runs and which `event_study`
supports by accepting any unit as the treated one.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd


def _check_years(outcome: pd.DataFrame, years: Sequence[int]) -> list[int]:
    missing = set(years) - set(outcome.index)
    if missing:
        raise ValueError(f"outcome is missing years: {sorted(missing)}")
    return list(years)


def pairwise_did(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
) -> pd.DataFrame:
    """The two-period difference in differences against each donor separately.

    This is the estimator an analyst reaches for first: pick the state that
    looks most like the site, compare the before-and-after change in each, and
    call the difference the effect. Running it against every donor in turn
    turns the arbitrariness of that choice into a measurable distribution.

    Three scalings are returned because they answer different questions and
    disagree:

    * `additive_billion_btu` is the estimate in energy units, which is what an
      M&V report has to deliver and what a bill is denominated in.
    * `avoided_percent` expresses the same quantity against the counterfactual
      implied by that donor, so it is directly comparable to the synthetic
      control's avoided energy use in notebook `03`.
    * `log_did` is the coefficient a log-outcome regression would return, and
      is computed as the mean of log values rather than the log of mean values.
      That distinction is not pedantry: only this version averages across
      donors to exactly the two-way fixed effects coefficient, which is the
      relationship notebook `04` uses to show that the panel regression is the
      unweighted mean of these 39 naive comparisons.

    Args:
        outcome: year by unit matrix of the outcome.
        treated: the treated unit.
        donors: comparison units. The treated unit is dropped if present.
        pre_years: baseline period, collapsed to a mean.
        post_years: reporting period, collapsed to a mean.

    Returns:
        One row per donor, indexed by donor.

    Raises:
        ValueError: no donors remain, or a requested year is missing.
    """
    donors = [d for d in donors if d != treated]
    if not donors:
        raise ValueError("no donors available after removing the treated unit")
    pre_years = _check_years(outcome, pre_years)
    post_years = _check_years(outcome, post_years)

    block = outcome.loc[pre_years + post_years, [treated, *donors]]
    if (block <= 0).to_numpy().any():
        raise ValueError("panel contains a non-positive value, so logs are undefined")

    treated_pre = float(outcome.loc[pre_years, treated].mean())
    treated_post = float(outcome.loc[post_years, treated].mean())
    logs = np.log(block)
    treated_log_change = float(
        logs.loc[post_years, treated].mean() - logs.loc[pre_years, treated].mean()
    )

    records = []
    for donor in donors:
        donor_pre = float(outcome.loc[pre_years, donor].mean())
        donor_post = float(outcome.loc[post_years, donor].mean())
        donor_log_change = float(
            logs.loc[post_years, donor].mean() - logs.loc[pre_years, donor].mean()
        )
        # What Washington would have used had it moved like this donor.
        counterfactual = treated_pre * (donor_post / donor_pre)
        records.append(
            {
                "donor": donor,
                "additive_billion_btu": (treated_post - treated_pre) - (donor_post - donor_pre),
                "avoided_percent": (counterfactual - treated_post) / counterfactual * 100,
                "log_did": treated_log_change - donor_log_change,
                "counterfactual_billion_btu": counterfactual,
            }
        )
    return pd.DataFrame(records).set_index("donor")


@dataclass(frozen=True)
class TwoWayResult:
    """A two-way fixed effects difference in differences, fitted on log outcome.

    Attributes:
        coefficient: the treatment coefficient, in logs.
        n_observations: rows in the estimating sample.
        n_units: units, treated plus controls.
        residual_std: residual standard deviation, reported as a description of
            fit only. It is not a standard error and must not be used as one.
    """

    coefficient: float
    n_observations: int
    n_units: int
    residual_std: float

    @property
    def avoided_percent(self) -> float:
        """The coefficient as avoided energy use, positive for a reduction."""
        return float((1.0 - np.exp(self.coefficient)) * 100)


def two_way_fixed_effects(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
) -> TwoWayResult:
    """Fit `log(y_it) = a_i + b_t + d * treated_it` by least squares.

    Written out with explicit dummies rather than called from a library,
    because the notebook's point is that with a single treated unit this
    regression is not doing anything mysterious. `did_closed_form` computes the
    identical number as a comparison of four means, and `tests/test_did.py`
    asserts the two agree.

    Args:
        outcome: year by unit matrix, strictly positive.
        treated: the treated unit.
        donors: control units.
        pre_years: untreated period for every unit.
        post_years: period in which `treated` is treated.

    Returns:
        A `TwoWayResult`.

    Raises:
        ValueError: no donors remain, a year is missing, or the panel contains
            a non-positive value.
    """
    donors = [d for d in donors if d != treated]
    if not donors:
        raise ValueError("no donors available after removing the treated unit")
    pre_years = _check_years(outcome, pre_years)
    post_years = _check_years(outcome, post_years)

    units = [treated, *donors]
    years = pre_years + post_years
    block = outcome.loc[years, units]
    if (block <= 0).to_numpy().any():
        raise ValueError("two-way fixed effects is fitted on logs, so values must be positive")

    long = block.melt(ignore_index=False, var_name="unit", value_name="value").reset_index()
    long.columns = ["year", "unit", "value"]
    long["log_value"] = np.log(long["value"])
    long["treated"] = ((long["unit"] == treated) & (long["year"].isin(post_years))).astype(float)

    design = pd.concat(
        [
            pd.Series(1.0, index=long.index, name="const"),
            pd.get_dummies(long["unit"], drop_first=True, dtype=float),
            pd.get_dummies(long["year"], drop_first=True, dtype=float),
            long["treated"],
        ],
        axis=1,
    )
    matrix = design.to_numpy(float)
    target = long["log_value"].to_numpy(float)
    beta, *_ = np.linalg.lstsq(matrix, target, rcond=None)
    residuals = target - matrix @ beta

    return TwoWayResult(
        coefficient=float(beta[list(design.columns).index("treated")]),
        n_observations=len(long),
        n_units=len(units),
        residual_std=float(residuals.std(ddof=1)),
    )


def two_way_placebo(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
) -> pd.DataFrame:
    """Two-way fixed effects refitted with each donor standing in as treated.

    The placebo distribution for the panel coefficient. As in
    `mvbaseline.inference.placebo_in_space`, the genuinely treated unit is left
    out of every placebo's control group, so its own drop cannot make an
    untreated unit look treated.

    Returns:
        One row per unit, indexed by unit, with `avoided_percent` and
        `is_treated`, ready for `mvbaseline.inference.permutation_p_value`.
    """
    donors = [d for d in donors if d != treated]
    records = []
    for unit in [treated, *donors]:
        pool = list(donors) if unit == treated else [d for d in donors if d != unit]
        fitted = two_way_fixed_effects(outcome, unit, pool, pre_years, post_years)
        records.append(
            {"unit": unit, "avoided_percent": fitted.avoided_percent, "is_treated": unit == treated}
        )
    return pd.DataFrame(records).set_index("unit")


def did_closed_form(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
) -> float:
    """The same estimate as four means, with no regression involved.

    With one treated unit and a balanced panel, the two-way fixed effects
    coefficient is exactly the treated unit's change in logs minus the
    unweighted mean change in logs across controls. Stating that explicitly
    makes two things visible that the regression output hides: the controls
    enter with equal weight regardless of how similar they are, and a state a
    hundredth of Washington's size counts as much as one twice its size.
    """
    donors = [d for d in donors if d != treated]
    pre_years, post_years = list(pre_years), list(post_years)
    logs = np.log(outcome.loc[pre_years + post_years, [treated, *donors]])
    treated_change = logs.loc[post_years, treated].mean() - logs.loc[pre_years, treated].mean()
    donor_changes = logs.loc[post_years, donors].mean() - logs.loc[pre_years, donors].mean()
    return float(treated_change - donor_changes.mean())


def event_study(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    years: Sequence[int],
    reference_year: int,
) -> pd.Series:
    """Per-year gap between the treated unit and the donor average, in logs.

    The two-period estimator collapses thirty baseline years and ten reporting
    years into two means and throws away everything about timing. This recovers
    it: for each year, the treated unit's log outcome minus the unweighted
    donor mean, expressed relative to the same quantity in `reference_year`.

    That is exactly the coefficient path a regression on event-time dummies
    would return, and it is what makes anticipation visible. A coefficient that
    departs from zero *before* the intervention year is either anticipation or
    a violation of parallel trends, and the design cannot tell you which.

    Args:
        outcome: year by unit matrix, strictly positive.
        treated: the treated unit.
        donors: control units.
        years: years to report, which should span well before the intervention.
        reference_year: the normalising year, whose coefficient is zero by
            construction. Convention is the last untreated year.

    Returns:
        Coefficients in logs, indexed by year.

    Raises:
        ValueError: the reference year is not among `years`.
    """
    donors = [d for d in donors if d != treated]
    years = _check_years(outcome, years)
    if reference_year not in years:
        raise ValueError(f"reference year {reference_year} is not in the requested years")

    logs = np.log(outcome.loc[years, [treated, *donors]])
    gap = logs[treated] - logs[donors].mean(axis=1)
    return (gap - gap.loc[reference_year]).rename("coefficient")


def parallel_trends_slope(coefficients: pd.Series, pre_years: Sequence[int]) -> tuple[float, float]:
    """Fit a straight line to the pre-treatment event-study path.

    Parallel trends cannot be tested where it matters, because the reporting
    period is exactly where the counterfactual is unobserved. What can be
    tested is whether the assumption already fails before treatment, which is
    weaker evidence than it is usually presented as: a flat pre-trend is
    consistent with parallel trends and does not establish it.

    Returns:
        `(slope_per_year, r_squared)`, the slope in natural-log units per year.
        Multiply by 100 for log points, the unit the notebooks report.
    """
    pre_years = [y for y in pre_years if y in coefficients.index]
    x = np.asarray(pre_years, dtype=float)
    y = coefficients.loc[pre_years].to_numpy(float)
    slope, intercept = np.polyfit(x, y, 1)
    fitted = slope * x + intercept
    total = ((y - y.mean()) ** 2).sum()
    r_squared = 1.0 - ((y - fitted) ** 2).sum() / total if total > 0 else 0.0
    return float(slope), float(r_squared)


def matching_scores(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    covariates: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Four defensible ways to decide which single state is most like the treated one.

    Every one of these is used in published comparison-group work and none is
    obviously wrong. They are computed together so notebook `04` can show that
    they disagree about which state to pick, which makes the choice of
    similarity metric a researcher degree of freedom rather than a technicality.

    The criteria, all oriented so that smaller is a better match:

    * `log_trend_rmse`: root mean squared distance between de-meaned log paths.
      Scale free, shape sensitive, the closest analogue to what the synthetic
      control optimises.
    * `level_distance`: absolute difference in mean baseline level. What an
      engineer comparing two plants would reach for first.
    * `growth_dissimilarity`: one minus the correlation of year-on-year growth
      rates. Ignores level entirely and asks only whether the two move together.
    * `covariate_distance`: Euclidean distance on standardised structural
      characteristics, when `covariates` is supplied. This is matching on
      confounders rather than on the outcome, which is what the matching
      literature actually recommends.

    Args:
        outcome: year by unit matrix, strictly positive.
        treated: the treated unit.
        donors: candidate comparators.
        pre_years: the baseline period. Only pre-treatment information is used,
            which is the point: screening on post-treatment outcomes would be
            selecting on the dependent variable.
        covariates: optional unit by characteristic frame, indexed by unit.

    Returns:
        One row per donor, one column per criterion, smaller meaning closer.
    """
    donors = [d for d in donors if d != treated]
    pre_years = _check_years(outcome, pre_years)
    block = outcome.loc[pre_years, [treated, *donors]]

    logs = np.log(block)
    demeaned = logs - logs.mean()
    scores = pd.DataFrame(index=pd.Index(donors, name="donor"))
    scores["log_trend_rmse"] = np.sqrt(
        ((demeaned[donors].sub(demeaned[treated], axis=0)) ** 2).mean()
    )
    scores["level_distance"] = (block[donors].mean() - block[treated].mean()).abs()
    growth = block.pct_change().dropna()
    scores["growth_dissimilarity"] = 1.0 - growth[donors].corrwith(growth[treated])

    if covariates is not None:
        standardised = (covariates - covariates.mean()) / covariates.std()
        difference = standardised.loc[donors] - standardised.loc[treated]
        scores["covariate_distance"] = np.sqrt((difference**2).sum(axis=1))
    return scores


def drift_adjusted_placebo(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
    window: Sequence[int],
    reference_year: int,
) -> pd.DataFrame:
    """The drift-adjusted two-way fixed effects estimate, for every unit as if treated.

    For each unit the baseline slope of its event-study path is removed from
    its two-way fixed effects coefficient, exactly as notebook `04` does for
    the treated unit, so the adjusted estimate gets a placebo distribution.
    The treated unit is left out of every placebo's controls. The adjusted
    estimate has no counterfactual path, so only `avoided_percent` is returned.
    """
    donors = [d for d in donors if d != treated]
    gap = float(np.mean(list(post_years)) - np.mean(list(pre_years)))
    records = []
    for unit in [treated, *donors]:
        controls = list(donors) if unit == treated else [d for d in donors if d != unit]
        coefficient = two_way_fixed_effects(outcome, unit, controls, pre_years, post_years)
        path = event_study(outcome, unit, controls, window, reference_year)
        slope, _ = parallel_trends_slope(path, pre_years)
        adjusted = coefficient.coefficient - slope * gap
        records.append(
            {
                "unit": unit,
                "avoided_percent": float((1.0 - np.exp(adjusted)) * 100),
                "is_treated": unit == treated,
            }
        )
    return pd.DataFrame(records).set_index("unit")
