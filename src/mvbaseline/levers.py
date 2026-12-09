"""One measure for every design lever, so levers can be ranked against each other.

A lever is a choice made before or around the estimator: which comparison
state, which estimator, where the reporting period ends, which donors are
allowed. Each lever has a default (the choice the study made, or the pooled
version of the same estimator) and a set of defensible alternatives the
project actually examined.

The measure is the same for every lever: the absolute shift in the headline
avoided energy use, in percentage points, between each alternative and the
default. A lever is summarised by the median shift and the largest shift
across its alternatives, with the number of alternatives beside them.

Why not a range (largest minus smallest answer)? A range grows with the number
of alternatives, so a lever with 39 alternatives would outrank a two-way switch
whatever their real influence. Why not the change in the mean across
estimators? Averaging lets opposite movements cancel and hides one estimator
moving a long way. The median and the largest shift avoid both.
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd


def shifts_from(default: float, alternatives: Iterable[float]) -> np.ndarray:
    """Absolute shift of each alternative answer from the default answer."""
    values = np.asarray(list(alternatives), dtype=float)
    return np.abs(values - float(default))


def paired_shifts(default: pd.Series, variant: pd.Series) -> np.ndarray:
    """Absolute shift, estimator by estimator, between two designs.

    `default` and `variant` are indexed by estimator. Only estimators present
    in both are compared, so a missing cell cannot silently become zero.
    """
    common = default.index.intersection(variant.index)
    if common.empty:
        raise ValueError("the two designs share no estimator")
    return np.abs(variant.loc[common].to_numpy(float) - default.loc[common].to_numpy(float))


def summarise_shifts(lever: str, default: str, shifts: Iterable[float]) -> dict[str, object]:
    """One row of the lever table: median and largest absolute shift.

    Raises:
        ValueError: no alternatives, or a non-finite shift.
    """
    values = np.abs(np.asarray(list(shifts), dtype=float))
    if values.size == 0:
        raise ValueError(f"lever {lever!r} has no alternatives")
    if not np.all(np.isfinite(values)):
        raise ValueError(f"lever {lever!r} has a non-finite shift")
    return {
        "lever": lever,
        "default": default,
        "alternatives": int(values.size),
        "median shift": float(np.median(values)),
        "largest shift": float(values.max()),
    }
