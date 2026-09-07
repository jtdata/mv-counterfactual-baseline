"""Counterfactual baselines for measurement and verification.

The study estimates avoided industrial electricity use in Washington after the
2001 Pacific Northwest aluminum smelter curtailment, and compares the
estimators an M&V practitioner and a causal inference practitioner would each
reach for on the same data.
"""

from mvbaseline.config import PATHS, SEED

__all__ = ["PATHS", "SEED"]
