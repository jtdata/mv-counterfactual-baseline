"""Synthetic control: a weighted average of donors as the adjusted baseline.

Abadie, Diamond and Hainmueller (2010). The counterfactual is built as a convex
combination of untreated units chosen to track the treated unit before the
intervention, and the gap after it is the estimated effect.

In M&V terms this is still a whole-unit adjusted baseline, but where it comes
from takes it outside ordinary IPMVP Option C practice, which projects the unit's
own history, and into programme impact evaluation. Instead of extrapolating
the site's own history, which notebook `02` showed drifting whenever the wider
trend breaks, it is assembled from comparable sites that experienced the same
period. The comparison group replaces the extrapolation.

**Simplification, stated rather than hidden.** The full method optimises a
second set of weights `V` over predictor variables. Here the only predictor is
the pre-treatment outcome path itself, with every pre-period year weighted
equally, which makes `V` the identity and reduces the problem to constrained
least squares on that path. This is a common and defensible variant when the
outcome history is long, and 30 baseline years is long. Adding economic
predictors and a fitted `V` is notebook `05`'s job, under its own ADR.

The weights are constrained to be non-negative and to sum to one. That is not
decoration. It forbids extrapolation, so the synthetic control can never be
more extreme than the donors it is built from, and it keeps the weights sparse
and readable, which is what makes notebook `03` able to show *which* states are
carrying the counterfactual.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize, nnls


def _simplex_from_unconstrained(unconstrained: np.ndarray) -> np.ndarray:
    """Map an unconstrained vector onto the simplex by softmax.

    The outer search in `fit_with_predictors` runs on an unconstrained
    parameterisation so a derivative-free optimiser never has to respect a
    constraint, and every point it visits is a valid set of predictor weights.
    """
    shifted = unconstrained - unconstrained.max()
    exponentiated = np.exp(shifted)
    return exponentiated / exponentiated.sum()


def solve_simplex_weights(
    design: np.ndarray, target: np.ndarray, *, penalty: float = 1e4
) -> np.ndarray:
    """Least squares on the simplex: non-negative weights summing to one.

    Non-negative least squares with a heavily weighted extra row standing in
    for the adding-up constraint. Deterministic, needs no starting point, and
    returns a sparse solution, which matters because the argument of notebook
    `03` is about *which* donors carry the counterfactual. The penalty is large
    enough that the constraint binds to within rounding, and the weights are
    renormalised afterwards so it holds exactly.

    General purpose constrained optimisers do badly here. SLSQP on unscaled
    state industrial electricity, where values run to six figures and the sum
    of squared residuals to 1e10, returned `success=False` with weights barely
    distinguishable from uniform and four times the necessary pre-period error.
    Callers must pass an already scaled `design` and `target`.

    Args:
        design: rows are matching targets, columns are donors.
        target: the treated unit's value for each matching target.

    Returns:
        Weights, non-negative and summing to one.

    Raises:
        ValueError: the optimiser returned an all-zero weight vector.
    """
    augmented = np.vstack([design, np.full((1, design.shape[1]), penalty)])
    augmented_target = np.concatenate([target, [penalty]])
    raw, _ = nnls(augmented, augmented_target)
    if raw.sum() <= 0:
        raise ValueError("optimiser returned an all-zero weight vector")
    return raw / raw.sum()


@dataclass(frozen=True)
class SyntheticControlResult:
    """A fitted synthetic control and the quantities read off it.

    Attributes:
        weights: donor weights, non-negative and summing to one, sorted
            descending and with negligible entries dropped.
        treated: the treated unit's observed outcome, all years.
        synthetic: the fitted counterfactual, all years.
        pre_years: years used to fit the weights.
        post_years: reporting period.
    """

    weights: pd.Series
    treated: pd.Series
    synthetic: pd.Series
    pre_years: tuple[int, ...]
    post_years: tuple[int, ...]

    @property
    def gaps(self) -> pd.Series:
        """Treated minus synthetic, every year. The estimated effect after treatment."""
        return (self.treated - self.synthetic).rename("gap")

    @property
    def pre_rmspe(self) -> float:
        """Root mean squared prediction error over the baseline period.

        The credibility gate. A synthetic control that cannot track the treated
        unit before the intervention has no standing to claim what would have
        happened after it. Read it alongside `post_rmspe`, never alone:
        notebook `03` shows a contaminated donor pool achieving a *better*
        pre-fit precisely because the contaminated donors were treated too.
        """
        return float(np.sqrt((self.gaps.loc[list(self.pre_years)] ** 2).mean()))

    @property
    def post_rmspe(self) -> float:
        return float(np.sqrt((self.gaps.loc[list(self.post_years)] ** 2).mean()))

    @property
    def rmspe_ratio(self) -> float:
        """Post over pre. The permutation test statistic in Abadie's inference."""
        return self.post_rmspe / self.pre_rmspe if self.pre_rmspe else np.inf

    @property
    def att(self) -> float:
        """Mean gap over the reporting period, in the outcome's own units."""
        return float(self.gaps.loc[list(self.post_years)].mean())

    @property
    def avoided_percent(self) -> float:
        """Avoided energy use as a percentage of the synthetic baseline.

        Positive means the treated unit consumed less than the counterfactual,
        matching the sign convention used from notebook `02` onward.
        """
        synthetic_post = self.synthetic.loc[list(self.post_years)]
        actual_post = self.treated.loc[list(self.post_years)]
        return float((synthetic_post - actual_post).sum() / synthetic_post.sum() * 100)

    def top_weights(self, n: int = 8) -> pd.Series:
        return self.weights.head(n)


def fit_synthetic_control(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
    *,
    weight_floor: float = 1e-4,
) -> SyntheticControlResult:
    """Fit donor weights on the baseline period and project them forward.

    Args:
        outcome: year by state matrix of the outcome.
        treated: treated unit column.
        donors: candidate control columns. The treated unit is removed if
            present, so a caller cannot accidentally let a unit be its own
            control.
        pre_years: baseline period the weights are fitted on.
        post_years: reporting period.
        weight_floor: weights below this are reported as zero, purely for
            legibility. The fitted values are used for the counterfactual
            before rounding.

    Returns:
        A `SyntheticControlResult`.

    Raises:
        ValueError: no donors left, or a requested year is missing.
    """
    donors = [d for d in donors if d != treated]
    if not donors:
        raise ValueError("no donors available after removing the treated unit")

    pre_years, post_years = list(pre_years), list(post_years)
    missing = set(pre_years + post_years) - set(outcome.index)
    if missing:
        raise ValueError(f"outcome is missing years: {sorted(missing)}")

    y_pre = outcome.loc[pre_years, treated].to_numpy(float)
    x_pre = outcome.loc[pre_years, donors].to_numpy(float)

    # Scale by the treated unit's own baseline mean before optimising. State
    # industrial electricity runs to six figures in billion Btu, so an
    # unscaled sum of squared residuals is around 1e10 and a general purpose
    # optimiser silently gives up near its starting point: SLSQP on the raw
    # values returned success=False and weights barely distinguishable from
    # uniform, for a pre-period error four times larger than necessary.
    scale = float(np.abs(y_pre).mean())
    if scale == 0:
        raise ValueError(f"{treated} has an all-zero baseline period")
    y_scaled, x_scaled = y_pre / scale, x_pre / scale

    raw = solve_simplex_weights(x_scaled, y_scaled)
    synthetic = pd.Series(
        outcome.loc[:, donors].to_numpy(float) @ raw, index=outcome.index, name="synthetic"
    )

    reported = pd.Series(raw, index=donors, name="weight")
    reported[reported < weight_floor] = 0.0
    reported = reported.sort_values(ascending=False)

    return SyntheticControlResult(
        weights=reported,
        treated=outcome[treated].rename("treated"),
        synthetic=synthetic,
        pre_years=tuple(pre_years),
        post_years=tuple(post_years),
    )


@dataclass(frozen=True)
class PredictorFitResult:
    """A synthetic control fitted on a predictor vector with optimised `V`.

    Attributes:
        control: the underlying fit, so every quantity in
            `SyntheticControlResult` is available unchanged.
        predictor_weights: the diagonal of `V`, non-negative and summing to
            one, indexed by predictor name. This is the second answer the
            method produces and the one usually left unreported.
        predictor_balance: treated value, synthetic value and gap for each
            predictor. The matching table Abadie's papers print, and the honest
            way to show whether a good outcome fit came at the cost of matching
            nothing else.
        outer_evaluations: how many candidate `V` vectors were tried.
        restarts_used: how many starting points the outer search used.
    """

    control: SyntheticControlResult
    predictor_weights: pd.Series
    predictor_balance: pd.DataFrame
    outer_evaluations: int
    restarts_used: int

    @property
    def weights(self) -> pd.Series:
        return self.control.weights

    @property
    def pre_rmspe(self) -> float:
        return self.control.pre_rmspe

    @property
    def rmspe_ratio(self) -> float:
        return self.control.rmspe_ratio

    @property
    def avoided_percent(self) -> float:
        return self.control.avoided_percent

    @property
    def att(self) -> float:
        return self.control.att


def _weights_from_v(
    v: np.ndarray, donor_predictors: np.ndarray, treated_predictors: np.ndarray
) -> np.ndarray:
    root = np.sqrt(v)
    return solve_simplex_weights(donor_predictors * root[:, None], treated_predictors * root)


def fit_with_predictors(
    outcome: pd.DataFrame,
    predictors: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
    *,
    restarts: int = 12,
    seed: int = 0,
    weight_floor: float = 1e-4,
) -> PredictorFitResult:
    """Fit donor weights `W` and predictor weights `V` as a nested problem.

    This is the estimator notebook `03` deliberately did not use. There the
    only matching target was the pre-treatment outcome path with every year
    weighted equally, which makes `V` the identity. Here the matching targets
    are a predictor vector, and how much each predictor counts is estimated
    rather than assumed.

    The nesting follows Abadie, Diamond and Hainmueller (2010):

    * **Inner problem.** Given `V`, choose `W` on the simplex to minimise the
      `V`-weighted distance between the treated unit's predictors and the donor
      combination's. Solved exactly by `solve_simplex_weights`.
    * **Outer problem.** Choose `V` on the simplex to minimise the resulting
      root mean squared prediction error on the *pre-treatment outcome path*.

    The outer objective is worth dwelling on, because it is the part that
    surprises people. `V` is not chosen to balance the predictors as well as
    possible. It is chosen so that the predictors it emphasises yield a
    counterfactual tracking the outcome before treatment. A predictor can
    therefore take zero weight while being perfectly well measured, simply
    because matching on it does not help reproduce the baseline.

    The outer surface is not convex and has flat regions, so one gradient-free
    search from one starting point is unreliable. `restarts` starting points
    are used: the uniform vector, one per predictor placing nearly all weight
    there, and Dirichlet draws for the remainder. The best is returned and
    `outer_evaluations` records what it cost.

    Args:
        outcome: year by unit matrix of the outcome.
        predictors: predictor by unit matrix, already standardised. See
            `mvbaseline.predictors.standardise`.
        treated: the treated unit.
        donors: candidate controls. The treated unit is removed if present.
        pre_years: baseline period, used for the outer objective.
        post_years: reporting period.
        restarts: starting points for the outer search.
        seed: seed for the Dirichlet starting points, so the fit is
            reproducible. Taken explicitly rather than from global numpy state.
        weight_floor: donor weights below this are reported as zero.

    Returns:
        A `PredictorFitResult`.

    Raises:
        ValueError: no donors remain, a year is missing, or a required unit is
            absent from `predictors`.
    """
    donors = [d for d in donors if d != treated]
    if not donors:
        raise ValueError("no donors available after removing the treated unit")

    pre_years, post_years = list(pre_years), list(post_years)
    missing_years = set(pre_years + post_years) - set(outcome.index)
    if missing_years:
        raise ValueError(f"outcome is missing years: {sorted(missing_years)}")
    missing_units = [u for u in [treated, *donors] if u not in predictors.columns]
    if missing_units:
        raise ValueError(f"predictors are missing units: {missing_units}")

    treated_predictors = predictors.loc[:, treated].to_numpy(float)
    donor_predictors = predictors.loc[:, donors].to_numpy(float)
    n_predictors = donor_predictors.shape[0]

    y_pre = outcome.loc[pre_years, treated].to_numpy(float)
    x_pre = outcome.loc[pre_years, donors].to_numpy(float)
    scale = float(np.abs(y_pre).mean())
    if scale == 0:
        raise ValueError(f"{treated} has an all-zero baseline period")

    evaluations = 0

    def outer_loss(unconstrained: np.ndarray) -> float:
        """Pre-treatment outcome RMSPE at the `V` implied by `unconstrained`."""
        nonlocal evaluations
        evaluations += 1
        v = _simplex_from_unconstrained(unconstrained)
        try:
            w = _weights_from_v(v, donor_predictors, treated_predictors)
        except ValueError:
            return float("inf")
        residual = (y_pre - x_pre @ w) / scale
        return float(np.sqrt((residual**2).mean()))

    rng = np.random.default_rng(seed)
    starts = [np.zeros(n_predictors)]
    for index in range(min(n_predictors, max(restarts - 1, 0))):
        emphasis = np.zeros(n_predictors)
        emphasis[index] = 3.0
        starts.append(emphasis)
    while len(starts) < restarts:
        starts.append(np.log(rng.dirichlet(np.ones(n_predictors)) + 1e-9))

    best_loss = float("inf")
    best_v = _simplex_from_unconstrained(starts[0])
    for start in starts:
        found = minimize(outer_loss, start, method="Nelder-Mead", options={"maxiter": 2000})
        if float(found.fun) < best_loss:
            best_loss = float(found.fun)
            best_v = _simplex_from_unconstrained(found.x)

    w = _weights_from_v(best_v, donor_predictors, treated_predictors)
    synthetic = pd.Series(
        outcome.loc[:, donors].to_numpy(float) @ w, index=outcome.index, name="synthetic"
    )
    reported = pd.Series(w, index=donors, name="weight")
    reported[reported < weight_floor] = 0.0

    control = SyntheticControlResult(
        weights=reported.sort_values(ascending=False),
        treated=outcome[treated].rename("treated"),
        synthetic=synthetic,
        pre_years=tuple(pre_years),
        post_years=tuple(post_years),
    )
    synthetic_predictors = donor_predictors @ w
    balance = pd.DataFrame(
        {
            "treated": treated_predictors,
            "synthetic": synthetic_predictors,
            "gap": treated_predictors - synthetic_predictors,
            "V": best_v,
        },
        index=predictors.index,
    )
    return PredictorFitResult(
        control=control,
        predictor_weights=pd.Series(best_v, index=predictors.index, name="V"),
        predictor_balance=balance,
        outer_evaluations=evaluations,
        restarts_used=len(starts),
    )
