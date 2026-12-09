"""The estimators notebook `06` compares, behind one interface.

Notebooks `02` through `05` each built one estimator and argued about it. This
module exists so they can be put side by side without the comparison being
contaminated by incidental differences in how each was called, what period it
used, or how its answer was scaled.

Every function here returns an `EstimatorResult` carrying the counterfactual
over all years, so the comparison table and every chart in notebook `06` are
computed from the same object in the same way.

**Why these are implemented rather than imported.** Four of them have library
implementations in R and one has a well known Python package. Writing them out
costs perhaps two hundred lines and buys three things the project needs: the
mechanism is visible in a repo that doubles as teaching material, the
comparison is not confounded by five packages disagreeing about periods,
scaling and defaults, and no estimator arrives with tuning choices nobody in
this repo made. Where a simplification is taken it is named in the docstring
rather than left for a reader to discover.

**Sign convention, as everywhere:** avoided energy use is positive when less
was consumed than the counterfactual predicted.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from mvbaseline.synth import solve_simplex_weights


@dataclass(frozen=True)
class EstimatorResult:
    """One estimator's answer, in a shape every other estimator also returns.

    Attributes:
        name: how the estimator is labelled in the comparison.
        treated: the treated unit's observed outcome, all years.
        counterfactual: what the estimator says would have happened, all years.
        pre_years: baseline period.
        post_years: reporting period.
        interval: optional `(low, high)` bounds on `avoided_percent`. Only
            three of these estimators produce one honestly, and the ones that
            do not return `None` rather than a placeholder.
        weights: donor weights where the estimator has them, empty otherwise.
        detail: anything estimator-specific worth showing, such as fitted
            variances or a rank.
    """

    name: str
    treated: pd.Series
    counterfactual: pd.Series
    pre_years: tuple[int, ...]
    post_years: tuple[int, ...]
    interval: tuple[float, float] | None = None
    weights: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    detail: dict[str, float] = field(default_factory=dict)

    @property
    def gaps(self) -> pd.Series:
        return (self.treated - self.counterfactual).rename("gap")

    @property
    def pre_rmspe(self) -> float:
        return float(np.sqrt((self.gaps.loc[list(self.pre_years)] ** 2).mean()))

    @property
    def pre_rmspe_percent(self) -> float:
        """Baseline error as a share of the treated unit's baseline level.

        The comparable version. Raw RMSPE is in billion Btu and says nothing
        without knowing the unit's size, which makes it useless for ranking
        estimators against each other.
        """
        level = float(self.treated.loc[list(self.pre_years)].mean())
        return self.pre_rmspe / level * 100 if level else float("inf")

    @property
    def att(self) -> float:
        """Mean gap over the reporting period, in the outcome's own units."""
        return float(self.gaps.loc[list(self.post_years)].mean())

    @property
    def avoided_percent(self) -> float:
        counterfactual_post = self.counterfactual.loc[list(self.post_years)]
        actual_post = self.treated.loc[list(self.post_years)]
        return float((counterfactual_post - actual_post).sum() / counterfactual_post.sum() * 100)

    @property
    def post_rmspe(self) -> float:
        return float(np.sqrt((self.gaps.loc[list(self.post_years)] ** 2).mean()))

    @property
    def rmspe_ratio(self) -> float:
        """Reporting-period RMSPE over baseline RMSPE: the registered test statistic.

        Defined the same way as `SyntheticControlResult.rmspe_ratio`, so every
        estimator can be put through the same permutation test.
        """
        return self.post_rmspe / self.pre_rmspe if self.pre_rmspe else float("inf")


def _check(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
) -> tuple[list[str], list[int], list[int]]:
    donors = [d for d in donors if d != treated]
    pre_years, post_years = list(pre_years), list(post_years)
    missing = set(pre_years + post_years) - set(outcome.index)
    if missing:
        raise ValueError(f"outcome is missing years: {sorted(missing)}")
    if treated not in outcome.columns:
        raise ValueError(f"{treated} is not a column of the outcome matrix")
    return donors, pre_years, post_years


def interrupted_time_series(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
) -> EstimatorResult:
    """Segmented regression on the treated unit alone. No donors are used.

    The `donors` argument is accepted and ignored so this estimator has the
    same signature as the others. That is deliberate: the comparison in
    notebook `06` varies the donor pool, and an estimator that cannot see the
    donor pool should visibly not move when it changes.

    The model fits a level and a slope to the whole series with a post-period
    indicator and an interaction:

        y_t = a + b*t + c*post_t + d*(t - t0)*post_t

    The counterfactual is the fitted line with `c` and `d` set to zero, which
    is the same extrapolation notebook `02` showed drifting whenever the
    national trend breaks. It is included because it is what a single-site M&V
    engagement without a comparison group can actually do.
    """
    _donors, pre_years, post_years = _check(outcome, treated, donors, pre_years, post_years)
    years = pre_years + post_years
    series = outcome.loc[years, treated].astype(float)
    first_post = float(min(post_years))
    # Centred on the first reporting year. Raw calendar years near 2000 make
    # the design matrix badly conditioned enough that a perfectly straight
    # series does not fit exactly, which a test caught.
    time = np.asarray(years, dtype=float) - first_post
    post_flag = (time >= 0).astype(float)

    design = np.column_stack([np.ones_like(time), time, post_flag, time * post_flag])
    beta, *_ = np.linalg.lstsq(design, series.to_numpy(float), rcond=None)

    counterfactual_design = np.column_stack(
        [np.ones_like(time), time, np.zeros_like(time), np.zeros_like(time)]
    )
    counterfactual = pd.Series(counterfactual_design @ beta, index=pd.Index(years, name="year"))
    return EstimatorResult(
        name="interrupted time series",
        treated=series,
        counterfactual=counterfactual,
        pre_years=tuple(pre_years),
        post_years=tuple(post_years),
        detail={"level_shift": float(beta[2]), "slope_shift": float(beta[3])},
    )


def augmented_synthetic_control(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
    *,
    ridge_lambda: float | None = None,
) -> EstimatorResult:
    """Synthetic control with a ridge correction for leftover baseline imbalance.

    Ben-Michael, Feller and Rothstein (2021). The motivation is exactly the
    problem notebook `05` documented: the synthetic control fits Washington's
    baseline to about 6.9% of its level, not to zero, and a synthetic control
    that does not reproduce the baseline has no guarantee of reproducing the
    counterfactual either.

    The augmentation estimates how that leftover imbalance maps into the
    reporting period, and subtracts it:

        counterfactual_t = sum_i w_i y_it + (y_pre_treated - sum_i w_i y_pre_i)' eta_t

    where `eta_t` comes from a ridge regression of each donor's outcome in year
    `t` on that donor's baseline path. The simplex weights are kept, so the
    correction is additive on top of the synthetic control rather than a
    replacement for it.

    The correction is allowed to leave the convex hull, which is the whole
    point and also the risk. Where the imbalance is large the augmentation can
    extrapolate a long way, and notebook `06` reports how far.

    Args:
        ridge_lambda: ridge penalty, expressed as a multiple of the mean
            diagonal of the unpenalised design. Relative rather than absolute,
            so it means the same thing on a panel of three donors and one of
            thirty-nine. Defaults to 0.01.
    """
    donors, pre_years, post_years = _check(outcome, treated, donors, pre_years, post_years)
    if not donors:
        raise ValueError("augmented synthetic control needs at least one donor")

    years = list(outcome.index)
    y_pre = outcome.loc[pre_years, treated].to_numpy(float)
    x_pre = outcome.loc[pre_years, donors].to_numpy(float)

    scale = float(np.abs(y_pre).mean())
    if scale == 0:
        raise ValueError(f"{treated} has an all-zero baseline period")
    weights = solve_simplex_weights(x_pre / scale, y_pre / scale)

    # Leftover baseline imbalance, in scaled units so the ridge penalty means
    # the same thing regardless of how large the state is.
    imbalance = (y_pre - x_pre @ weights) / scale

    # Ridge of donor outcome on donor baseline path, centred so the intercept
    # is not penalised.
    predictors = (x_pre / scale).T
    centre = predictors.mean(axis=0)
    centred = predictors - centre
    # The penalty has to be relative to the size of the design, not an absolute
    # number of years. A fixed penalty of `len(pre_years)` was tried first and
    # swamped the signal entirely on a panel with three donors, leaving the
    # correction at essentially zero while still nudging the baseline fit
    # enough to look as though it had worked.
    unpenalised = centred.T @ centred
    reference = float(np.trace(unpenalised)) / centred.shape[1]
    penalty = 0.01 * reference if ridge_lambda is None else float(ridge_lambda) * reference
    gram = unpenalised + penalty * np.eye(centred.shape[1])

    counterfactual_values = []
    for year in years:
        donor_year = outcome.loc[year, donors].to_numpy(float) / scale
        eta = np.linalg.solve(gram, centred.T @ (donor_year - donor_year.mean()))
        correction = float(imbalance @ eta)
        base = float(donor_year @ weights)
        counterfactual_values.append((base + correction) * scale)

    counterfactual = pd.Series(counterfactual_values, index=outcome.index, name="counterfactual")
    reported = pd.Series(weights, index=donors, name="weight")
    reported[reported < 1e-4] = 0.0
    return EstimatorResult(
        name="augmented synthetic control",
        treated=outcome[treated].astype(float),
        counterfactual=counterfactual,
        pre_years=tuple(pre_years),
        post_years=tuple(post_years),
        weights=reported.sort_values(ascending=False),
        detail={
            "baseline imbalance, scaled": float(np.sqrt((imbalance**2).mean())),
            "ridge lambda": penalty,
        },
    )


def _regularised_unit_weights(
    x_pre: np.ndarray, y_pre: np.ndarray, zeta: float
) -> tuple[np.ndarray, float]:
    """Simplex weights with an intercept and an L2 penalty, as synthetic DiD uses.

    Two differences from the plain synthetic control matter. The intercept
    means the donors have to reproduce the treated unit's baseline *shape*
    rather than its level, because a constant offset is free. The penalty
    spreads weight across donors instead of concentrating it, which is what
    makes the estimator less sensitive to any single donor.
    """
    n_donors = x_pre.shape[1]
    n_pre = x_pre.shape[0]

    def loss(parameters: np.ndarray) -> float:
        intercept, raw = parameters[0], parameters[1:]
        shifted = raw - raw.max()
        weights = np.exp(shifted)
        weights = weights / weights.sum()
        residual = y_pre - intercept - x_pre @ weights
        return float((residual @ residual) / n_pre + zeta**2 * n_pre * (weights @ weights))

    start = np.concatenate([[float(y_pre.mean() - x_pre.mean())], np.zeros(n_donors)])
    found = minimize(loss, start, method="Nelder-Mead", options={"maxiter": 20000, "fatol": 1e-12})
    raw = found.x[1:]
    shifted = raw - raw.max()
    weights = np.exp(shifted)
    return weights / weights.sum(), float(found.x[0])


def synthetic_difference_in_differences(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
) -> EstimatorResult:
    """Arkhangelsky, Athey, Hirshberg, Imbens and Wager (2021).

    Sits between difference in differences and synthetic control, and the
    comparison in notebook `06` is the reason to include it. Two-way fixed
    effects weights every donor and every baseline year equally, which notebook
    `04` showed to be its central weakness. Synthetic control weights donors
    but still treats every baseline year alike. This weights both:

    * **Unit weights** are chosen so the weighted donors track the treated unit
      before treatment *up to a constant*, unlike synthetic control which must
      match the level too. An L2 penalty keeps the weights spread out.
    * **Time weights** are chosen so the weighted baseline years predict each
      donor's reporting-period average, which downweights baseline years that
      say nothing about the reporting period.

    The estimate is then a difference in differences computed with both sets of
    weights, so it keeps the fixed-effects structure and drops the assumption
    that everything is equally informative.

    The penalty `zeta` follows the paper's proposal, scaled from the
    donor-by-donor first differences over the baseline.
    """
    donors, pre_years, post_years = _check(outcome, treated, donors, pre_years, post_years)
    if not donors:
        raise ValueError("synthetic difference in differences needs at least one donor")

    y_pre = outcome.loc[pre_years, treated].to_numpy(float)
    x_pre = outcome.loc[pre_years, donors].to_numpy(float)
    x_post = outcome.loc[post_years, donors].to_numpy(float)

    # The paper's regularisation: the standard deviation of donor first
    # differences over the baseline, scaled by the number of reporting periods.
    differences = np.diff(x_pre, axis=0)
    zeta = float((len(post_years) ** 0.25) * differences.std(ddof=1)) if differences.size else 0.0

    unit_weights, intercept = _regularised_unit_weights(x_pre, y_pre, zeta)

    # Time weights: which baseline years predict the donors' reporting average.
    donor_post_mean = x_post.mean(axis=0)
    time_weights, _ = _regularised_unit_weights(x_pre.T, donor_post_mean, 0.0)

    weighted_donor_pre = float(time_weights @ (x_pre @ unit_weights))
    weighted_donor_post = float((x_post @ unit_weights).mean())
    weighted_treated_pre = float(time_weights @ y_pre)
    weighted_treated_post = float(outcome.loc[post_years, treated].mean())

    att = (weighted_treated_post - weighted_treated_pre) - (
        weighted_donor_post - weighted_donor_pre
    )

    # Express as a counterfactual path so the result matches every other
    # estimator: the weighted donor path, shifted so it meets the treated
    # unit's time-weighted baseline level.
    donor_path = outcome.loc[:, donors].to_numpy(float) @ unit_weights
    shift = weighted_treated_pre - weighted_donor_pre
    counterfactual = pd.Series(donor_path + shift, index=outcome.index, name="counterfactual")

    reported = pd.Series(unit_weights, index=donors, name="weight")
    reported[reported < 1e-4] = 0.0
    return EstimatorResult(
        name="synthetic difference in differences",
        treated=outcome[treated].astype(float),
        counterfactual=counterfactual,
        pre_years=tuple(pre_years),
        post_years=tuple(post_years),
        weights=reported.sort_values(ascending=False),
        detail={
            "att from the weighted 2x2": float(att),
            "zeta": zeta,
            "intercept": float(intercept),
            "effective donors": float(1.0 / (unit_weights**2).sum()),
            "effective baseline years": float(1.0 / (time_weights**2).sum()),
        },
    )


def matrix_completion(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
    *,
    rank_penalty: float | None = None,
    max_iterations: int = 500,
    tolerance: float = 1e-7,
) -> EstimatorResult:
    """Athey, Bayati, Doudchenko, Imbens and Khosravi (2021), by soft-impute.

    Treats the problem as missing data rather than as a comparison group. The
    treated unit's reporting-period entries are blanked out, and a low-rank
    matrix is fitted to everything that remains. The values that appear in the
    blanked cells are the counterfactual.

    The appeal is that it makes no assumption about which donors resemble the
    treated unit and no assumption of parallel trends. It assumes instead that
    the whole panel is driven by a small number of latent factors, which is a
    strong assumption of a different kind and one that cannot be checked
    directly. Notebook `06` includes it because a method resting on a different
    assumption is more informative than another that rests on the same one.

    Fitted by iterative singular value soft-thresholding: fill the missing
    cells with the current estimate, take the SVD, shrink the singular values
    by `rank_penalty`, repeat. Values are centred and scaled by column first,
    so a state a hundred times larger than another does not dominate the
    factors.

    **The shrinkage is then undone.** Soft-thresholding is a shrinkage
    estimator, so it pulls the imputed cells toward the column mean, which for
    this problem means pulling the counterfactual toward the treated unit's own
    baseline level and biasing the estimated effect toward zero. On a panel
    built to be exactly rank one with a known 30% effect, the shrunk fit
    reported 21%. So the threshold is used only to *choose the rank*, and the
    factors are then refitted at that rank with the singular values left alone,
    which recovers 30.00%. This debiasing step is standard and its absence is
    the sort of quiet bias a comparison notebook must not carry.

    Args:
        rank_penalty: singular value threshold. Defaults to a fifth of the
            largest singular value of the observed matrix, which keeps a few
            factors on panels of this shape.
        max_iterations: cap on the soft-impute loop.
        tolerance: relative change at which the loop stops.
    """
    donors, pre_years, post_years = _check(outcome, treated, donors, pre_years, post_years)
    if not donors:
        raise ValueError("matrix completion needs at least one donor")

    years = pre_years + post_years
    units = [treated, *donors]
    observed = outcome.loc[years, units].to_numpy(float)

    mask = np.ones(observed.shape, dtype=bool)
    treated_column = units.index(treated)
    post_set = set(post_years)
    for row, year in enumerate(years):
        if year in post_set:
            mask[row, treated_column] = False

    # Centre and scale every column on the baseline period only. Two reasons,
    # and both were found by tests rather than reasoned out in advance.
    #
    # Using the whole column would let the treated unit's reporting period, the
    # very thing being imputed, set the scale of its own imputation. Using each
    # column's *observed* cells fixes the leak but introduces a subtler
    # problem: the treated column would then be centred on 25 baseline years
    # while every donor is centred on all 35, so a panel that is exactly rank
    # one in levels stops being rank one once scaled, and the completion misses
    # by half. Scaling everything on the baseline is leak-free and symmetric.
    baseline_rows = [index for index, year in enumerate(years) if year not in post_set]
    baseline_block = observed[baseline_rows, :]
    centre = baseline_block.mean(axis=0)
    spread = baseline_block.std(axis=0, ddof=0)
    spread[spread == 0] = 1.0
    scaled = (observed - centre) / spread

    if rank_penalty is None:
        rank_penalty = float(np.linalg.svd(np.where(mask, scaled, 0.0), compute_uv=False)[0]) / 5

    filled = np.where(mask, scaled, 0.0)
    previous = filled.copy()
    iterations = 0
    for step in range(1, max_iterations + 1):
        iterations = step
        u, singular, vt = np.linalg.svd(filled, full_matrices=False)
        shrunk = np.maximum(singular - rank_penalty, 0.0)
        low_rank = (u * shrunk) @ vt
        filled = np.where(mask, scaled, low_rank)
        change = np.linalg.norm(filled - previous) / max(np.linalg.norm(previous), 1e-12)
        previous = filled.copy()
        if change < tolerance:
            break

    u, singular, vt = np.linalg.svd(filled, full_matrices=False)
    shrunk = np.maximum(singular - rank_penalty, 0.0)
    rank = int((shrunk > 1e-9).sum())

    # Debias: keep the rank the threshold chose, drop the shrinkage.
    if rank > 0:
        for _ in range(max_iterations):
            u, singular, vt = np.linalg.svd(filled, full_matrices=False)
            hard = singular.copy()
            hard[rank:] = 0.0
            low_rank = (u * hard) @ vt
            refilled = np.where(mask, scaled, low_rank)
            change = np.linalg.norm(refilled - filled) / max(np.linalg.norm(filled), 1e-12)
            filled = refilled
            if change < tolerance:
                break
        u, singular, vt = np.linalg.svd(filled, full_matrices=False)
        hard = singular.copy()
        hard[rank:] = 0.0
        low_rank = (u * hard) @ vt
    else:
        low_rank = (u * shrunk) @ vt
    fitted = low_rank * spread + centre

    counterfactual = pd.Series(
        fitted[:, treated_column], index=pd.Index(years, name="year"), name="counterfactual"
    )
    return EstimatorResult(
        name="matrix completion",
        treated=outcome.loc[years, treated].astype(float),
        counterfactual=counterfactual,
        pre_years=tuple(pre_years),
        post_years=tuple(post_years),
        detail={
            "rank penalty": float(rank_penalty),
            "effective rank": float(rank),
            "iterations": float(iterations),
        },
    )


def structural_time_series(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
    *,
    interval_z: float = 1.96,
) -> EstimatorResult:
    """A local level model with a donor regressor, fitted by maximum likelihood.

    The estimator in this family that practitioners actually reach for is
    CausalImpact, which puts a Bayesian structural time series behind the
    counterfactual and returns a credible interval. This is its
    maximum-likelihood cousin and the difference is stated rather than glossed:
    there are no priors here, the variances are point estimates rather than
    drawn from a posterior, and the band returned is a Gaussian predictive
    interval rather than a credible interval. It will be narrower than
    CausalImpact's, because it does not carry parameter uncertainty.

    The model is

        y_t = mu_t + beta * x_t + e_t,      e_t ~ N(0, obs_var)
        mu_{t+1} = mu_t + w_t,              w_t ~ N(0, level_var)

    where `x_t` is the donor average. The local level absorbs slow drift that a
    fixed trend cannot, which is the property notebook `04` showed mattered:
    Washington drifted against the donor pool at 0.93 log points a year across
    the baseline, and a random-walk level can follow that where a straight line
    charges it to the intervention.

    Variances are fitted on the baseline period only by maximising the
    Kalman filter's likelihood, then the filter is run forward through the
    reporting period with the treated observations withheld, so the reporting
    period cannot inform the counterfactual.

    Args:
        interval_z: multiplier on the predictive standard deviation. 1.96 for a
            nominal 95% band.
    """
    donors, pre_years, post_years = _check(outcome, treated, donors, pre_years, post_years)
    if not donors:
        raise ValueError("the structural time series needs at least one donor as a regressor")

    years = pre_years + post_years
    y = outcome.loc[years, treated].to_numpy(float)
    x = outcome.loc[years, donors].to_numpy(float).mean(axis=1)
    n_pre = len(pre_years)

    scale = float(np.abs(y[:n_pre]).mean())
    y_scaled, x_scaled = y / scale, x / scale

    def filter_pass(
        observation_var: float, level_var: float, beta: float, upto: int
    ) -> tuple[float, float, float]:
        """Run the Kalman filter over the first `upto` points; return level, variance, loglik."""
        level, variance, loglik = y_scaled[0] - beta * x_scaled[0], 1e4, 0.0
        for index in range(upto):
            predicted_variance = variance + level_var
            residual = y_scaled[index] - (level + beta * x_scaled[index])
            residual_variance = predicted_variance + observation_var
            loglik += -0.5 * (
                np.log(2 * np.pi * residual_variance) + residual**2 / residual_variance
            )
            gain = predicted_variance / residual_variance
            level = level + gain * residual
            variance = predicted_variance * (1 - gain)
        return level, variance, loglik

    def negative_loglik(parameters: np.ndarray) -> float:
        observation_var, level_var = np.exp(parameters[0]), np.exp(parameters[1])
        _, _, loglik = filter_pass(observation_var, level_var, parameters[2], n_pre)
        return -loglik

    start = np.array([np.log(0.01), np.log(0.001), 0.0])
    found = minimize(negative_loglik, start, method="Nelder-Mead", options={"maxiter": 5000})
    observation_var, level_var, beta = (
        float(np.exp(found.x[0])),
        float(np.exp(found.x[1])),
        float(found.x[2]),
    )

    # Filtered counterfactual over the baseline, then projected forward with
    # the treated series withheld so the reporting period cannot inform it.
    level, variance = y_scaled[0] - beta * x_scaled[0], 1e4
    counterfactual_scaled, band = [], []
    for index in range(len(years)):
        predicted_variance = variance + level_var
        prediction = level + beta * x_scaled[index]
        counterfactual_scaled.append(prediction)
        band.append(np.sqrt(predicted_variance + observation_var))
        if index < n_pre:
            residual = y_scaled[index] - prediction
            residual_variance = predicted_variance + observation_var
            gain = predicted_variance / residual_variance
            level = level + gain * residual
            variance = predicted_variance * (1 - gain)
        else:
            variance = predicted_variance

    counterfactual = pd.Series(
        np.asarray(counterfactual_scaled) * scale, index=pd.Index(years, name="year")
    )
    spread = np.asarray(band) * scale
    post_positions = [years.index(year) for year in post_years]
    counterfactual_post = counterfactual.loc[post_years].to_numpy(float)
    actual_post = y[[years.index(year) for year in post_years]]
    total_spread = float(np.sqrt((spread[post_positions] ** 2).sum()))

    saved = counterfactual_post.sum() - actual_post.sum()
    low = (saved - interval_z * total_spread) / counterfactual_post.sum() * 100
    high = (saved + interval_z * total_spread) / counterfactual_post.sum() * 100

    return EstimatorResult(
        name="structural time series",
        treated=outcome.loc[years, treated].astype(float),
        counterfactual=counterfactual,
        pre_years=tuple(pre_years),
        post_years=tuple(post_years),
        interval=(float(low), float(high)),
        detail={
            "observation variance": observation_var,
            "level variance": level_var,
            "donor coefficient": beta,
            "log likelihood": float(-found.fun),
        },
    )


def trend_baseline_estimator(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
) -> EstimatorResult:
    """The IPMVP Option C adjusted baseline from notebook `02`, in this interface.

    A straight line fitted to the treated unit's baseline and projected
    forward. `donors` is accepted and ignored, like `interrupted_time_series`,
    because this method has no comparison group and must visibly not move when
    the donor pool changes.

    This is the M&V industry default and the reason the project exists. It is
    included in the bake-off not because it is expected to win but because a
    comparison that omits the method actually used in practice is not a
    comparison anybody can act on.
    """
    _donors, pre_years, post_years = _check(outcome, treated, donors, pre_years, post_years)
    years = pre_years + post_years
    baseline = outcome.loc[pre_years, treated].to_numpy(float)
    slope, intercept = np.polyfit(np.asarray(pre_years, dtype=float), baseline, 1)
    projected = pd.Series(
        slope * np.asarray(years, dtype=float) + intercept, index=pd.Index(years, name="year")
    )
    return EstimatorResult(
        name="ASHRAE G14 trend baseline",
        treated=outcome.loc[years, treated].astype(float),
        counterfactual=projected,
        pre_years=tuple(pre_years),
        post_years=tuple(post_years),
        detail={"slope": float(slope)},
    )


def two_way_fixed_effects_estimator(
    outcome: pd.DataFrame,
    treated: str,
    donors: Sequence[str],
    pre_years: Sequence[int],
    post_years: Sequence[int],
) -> EstimatorResult:
    """The panel estimator from notebook `04`, expressed as a counterfactual path.

    Notebook `04` established that with one treated unit this is the unweighted
    mean of the pairwise comparisons, computed in logs. The counterfactual is
    therefore the equal-weighted donor geometric mean, shifted so it meets the
    treated unit's baseline. Reconstructing the path rather than reporting the
    coefficient is what lets it be charted and scored beside the others.
    """
    donors, pre_years, post_years = _check(outcome, treated, donors, pre_years, post_years)
    if not donors:
        raise ValueError("two-way fixed effects needs at least one donor")
    years = pre_years + post_years
    block = outcome.loc[years, [treated, *donors]]
    if (block <= 0).to_numpy().any():
        raise ValueError("two-way fixed effects is fitted on logs, so values must be positive")

    logs = np.log(block)
    donor_mean = logs[donors].mean(axis=1)
    offset = float(logs.loc[pre_years, treated].mean() - donor_mean.loc[pre_years].mean())
    counterfactual = np.exp(donor_mean + offset).rename("counterfactual")
    return EstimatorResult(
        name="two-way fixed effects",
        treated=outcome.loc[years, treated].astype(float),
        counterfactual=counterfactual,
        pre_years=tuple(pre_years),
        post_years=tuple(post_years),
        detail={"log offset": offset},
    )
