"""Headline results written to disk, so prose and the site never retype them.

Each notebook that produces a number the README or the published site quotes
writes it here, to `reports/results_<name>.json`, at the end of its run. The
site build reads these files and fails if one is missing, so a page cannot
show a number the notebooks did not produce. See ADR-0008.
"""

from __future__ import annotations

import json
import math
import numbers
from collections.abc import Mapping
from pathlib import Path

from mvbaseline.config import PATHS


def results_path(name: str, reports: Path = PATHS.reports) -> Path:
    """Where the results named `name` live."""
    if not name.isidentifier():
        raise ValueError(f"results name must be a plain identifier, got {name!r}")
    return reports / f"results_{name}.json"


def write_results(
    name: str, values: Mapping[str, float | int | str], reports: Path = PATHS.reports
) -> Path:
    """Write one notebook's headline numbers as JSON and return the path.

    Values are converted to plain Python types so numpy scalars serialise. A
    non-finite number is refused: a NaN in a headline is a bug upstream, and
    writing it would let the site publish it.
    """
    clean: dict[str, float | int | str] = {}
    for key, value in values.items():
        if isinstance(value, str):
            clean[key] = value
            continue
        if isinstance(value, numbers.Integral):
            clean[key] = int(value)
            continue
        number = float(value)
        if not math.isfinite(number):
            raise ValueError(f"{name}.{key} is not finite: {value!r}")
        clean[key] = number
    path = results_path(name, reports)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(clean, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def read_results(name: str, reports: Path = PATHS.reports) -> dict[str, float | int | str]:
    """Read one results file, failing loudly if the notebook has not written it."""
    path = results_path(name, reports)
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing. It is written by the notebooks: .\\make.ps1 nb"
        )
    return json.loads(path.read_text(encoding="utf-8"))
