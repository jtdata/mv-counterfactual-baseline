"""One place to set matplotlib style for anything published from this repo.

Per the notebook standard, no chart that ends up in `reports/figures/` uses
matplotlib's defaults. `set_style()` is called once, before the first figure in
a notebook.
"""

from __future__ import annotations

import matplotlib.pyplot as plt

#: Shared category colours, kept here rather than re-picked per chart so a
#: reader comparing two figures can rely on a colour meaning the same thing in
#: both. Roles are kept separate on purpose:
#:
#: * ``treated`` / ``synthetic`` are the two lines of every path plot. They
#:   carry the entire argument, so nothing else may use them.
#: * ``donor`` is the grey of the placebo spaghetti, deliberately recessive.
#: * ``baseline`` / ``reporting`` shade the two study periods.
#: * ``emphasis`` highlights one donor or one year among otherwise neutral
#:   ones. Never reused for treated or synthetic.
PALETTE = {
    "treated": "#B0432E",
    "synthetic": "#1B7A72",
    "donor": "#B0B7C0",
    "baseline": "#EEF2F7",
    "reporting": "#FCF3E7",
    "reference_line": "#141D26",
    "emphasis": "#1F6FEB",
    "neutral": "#5A6472",
}


def set_style() -> None:
    """Apply the shared rcParams. Safe to call more than once."""
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#3A3F4B",
            "axes.grid": False,
            "axes.axisbelow": True,
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "legend.frameon": False,
        }
    )
