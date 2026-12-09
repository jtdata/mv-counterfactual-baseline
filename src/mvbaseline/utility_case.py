"""The utility-level design for Initiative 937 (ADR-0009): many treated units.

The state-level cases have one treated unit, so every estimator there is built
around a single treated column. Here 16 utilities are treated together and 15
are not, so the estimator is the group difference in differences and the
inference is randomization inference: reassign which utilities are "treated"
and see how unusual the real assignment's estimate is.

With a balanced panel and one adoption date, two-way fixed effects with utility
and year effects and one treated-times-post coefficient is exactly the
difference between the treated group's mean change and the comparison group's
mean change, in logs. `group_did` computes it that way, the mechanism the
notebook explains, and `tests/test_utility_case.py` checks it against the
regression.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd


def _weights(units: Sequence, weights: pd.Series | None) -> np.ndarray:
    if weights is None:
        return np.full(len(units), 1.0 / len(units))
    w = weights.reindex(list(units)).to_numpy(float)
    if np.isnan(w).any() or (w <= 0).any():
        raise ValueError("every unit needs a positive weight")
    return w / w.sum()


def group_did(
    log_outcome: pd.DataFrame,
    treated: Sequence,
    controls: Sequence,
    pre_years: Sequence[int],
    post_years: Sequence[int],
    weights: pd.Series | None = None,
) -> float:
    """Two-way fixed effects coefficient for a group treated at one date, in logs.

    `log_outcome` is year by unit. Each unit's change is its post mean minus
    its pre mean; the coefficient is the (weighted) mean change of the treated
    units minus that of the controls. Negative means use fell.
    """
    change = log_outcome.loc[list(post_years)].mean() - log_outcome.loc[list(pre_years)].mean()
    treated_change = float(change[list(treated)].to_numpy() @ _weights(treated, weights))
    control_change = float(change[list(controls)].to_numpy() @ _weights(controls, weights))
    return treated_change - control_change


def avoided_percent(coefficient: float) -> float:
    """A log coefficient as avoided energy use, positive for a reduction."""
    return float((1.0 - np.exp(coefficient)) * 100)


def randomization_inference(
    log_outcome: pd.DataFrame,
    treated: Sequence,
    controls: Sequence,
    pre_years: Sequence[int],
    post_years: Sequence[int],
    *,
    draws: int,
    seed: int,
    weights: pd.Series | None = None,
) -> dict[str, float | np.ndarray]:
    """Reassign treatment among all units and rank the real estimate.

    Each draw picks `len(treated)` units at random from treated plus controls
    and recomputes `group_did`. The test is one-sided towards reduced use: the
    p-value is the share of draws, counting the real assignment as one of
    them, whose coefficient is at or below the real one. The floor is
    `1 / (draws + 1)`.
    """
    units = [*treated, *controls]
    rng = np.random.default_rng(seed)
    observed = group_did(log_outcome, treated, controls, pre_years, post_years, weights)
    change = log_outcome.loc[list(post_years)].mean() - log_outcome.loc[list(pre_years)].mean()
    change = change[units].to_numpy(float)
    w = np.ones(len(units)) if weights is None else weights.reindex(units).to_numpy(float)
    k = len(treated)
    distribution = np.empty(draws)
    for i in range(draws):
        mask = np.zeros(len(units), dtype=bool)
        mask[rng.choice(len(units), size=k, replace=False)] = True
        distribution[i] = (change[mask] @ w[mask]) / w[mask].sum() - (change[~mask] @ w[~mask]) / w[
            ~mask
        ].sum()
    p_value = (1 + int((distribution <= observed).sum())) / (draws + 1)
    return {
        "coefficient": observed,
        "p_value": p_value,
        "floor": 1 / (draws + 1),
        "distribution": distribution,
    }


def group_event_study(
    log_outcome: pd.DataFrame,
    treated: Sequence,
    controls: Sequence,
    reference_year: int,
    *,
    draws: int = 0,
    seed: int = 0,
) -> pd.DataFrame:
    """Per-year gap, treated mean minus comparison mean in logs, zero at `reference_year`.

    With `draws`, adds the 5th and 95th percentiles of the same path under
    random reassignment of treatment, as a band.
    """

    def path(t_units, c_units) -> pd.Series:
        gap = log_outcome[list(t_units)].mean(axis=1) - log_outcome[list(c_units)].mean(axis=1)
        return gap - gap.loc[reference_year]

    result = pd.DataFrame({"gap": path(treated, controls)})
    if draws:
        units = np.array([*treated, *controls], dtype=object)
        rng = np.random.default_rng(seed)
        k = len(treated)
        paths = []
        for _ in range(draws):
            mask = np.zeros(len(units), dtype=bool)
            mask[rng.choice(len(units), size=k, replace=False)] = True
            paths.append(path(units[mask], units[~mask]))
        stacked = pd.concat(paths, axis=1)
        result["band 5th"] = stacked.quantile(0.05, axis=1)
        result["band 95th"] = stacked.quantile(0.95, axis=1)
    return result


def gap_slope(gap: pd.Series, years: Sequence[int]) -> tuple[float, float]:
    """Linear slope of the gap over `years`, in log points a year, and its r-squared."""
    x = np.asarray(list(years), dtype=float)
    y = gap.loc[list(years)].to_numpy(float)
    slope, intercept = np.polyfit(x, y, 1)
    fitted = slope * x + intercept
    ss_res = float(((y - fitted) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return float(slope * 100), (1 - ss_res / ss_tot) if ss_tot else float("nan")
