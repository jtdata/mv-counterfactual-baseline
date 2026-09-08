"""Synthetic control: a weighted average of donors as the adjusted baseline.

Abadie, Diamond and Hainmueller (2010). The counterfactual is built as a convex
combination of untreated units chosen to track the treated unit before the
intervention, and the gap after it is the estimated effect.

In M&V terms this is still an IPMVP Option C adjusted baseline. What changes
from notebook `02` is where the baseline comes from: instead of extrapolating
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
from scipy.optimize import nnls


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

    # Non-negative least squares with a heavily weighted extra row standing in
    # for the adding-up constraint. Deterministic, needs no starting point, and
    # returns a sparse solution, which matters here because the whole argument
    # of notebook 03 is about *which* donors carry the counterfactual. The
    # penalty is large enough that the constraint binds to within rounding, and
    # the weights are renormalised afterwards so it holds exactly.
    penalty = 1e4
    design = np.vstack([x_scaled, np.full((1, len(donors)), penalty)])
    target = np.concatenate([y_scaled, [penalty]])
    raw, _ = nnls(design, target)

    if raw.sum() <= 0:
        raise ValueError("optimiser returned an all-zero weight vector")
    raw = raw / raw.sum()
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
