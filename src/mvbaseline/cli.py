"""Fetch raw data into `data/raw/`. Nothing else writes there.

Each dataset is downloaded from its own source rather than redistributed, so a
clean clone can reproduce the study without this repo carrying the data.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import requests

from mvbaseline.config import PATHS

logger = logging.getLogger(__name__)

SOURCES = {
    "seds": (
        "https://www.eia.gov/state/seds/sep_use/total/csv/use_all_btu.csv",
        PATHS.raw / "seds" / "use_all_btu.csv",
        "EIA State Energy Data System, consumption in billion Btu by state, "
        "sector and energy source, 1960 onward.",
    ),
}


def fetch(name: str, *, force: bool = False) -> Path:
    """Download one dataset if it is not already present.

    Raises:
        KeyError: unknown dataset name.
    """
    if name not in SOURCES:
        raise KeyError(f"unknown dataset {name!r}. Known: {', '.join(sorted(SOURCES))}")
    url, dest, _ = SOURCES[name]
    if dest.exists() and not force:
        logger.info("%s already present at %s", name, dest)
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    logger.info("downloading %s from %s", name, url)
    response = requests.get(url, timeout=120)
    response.raise_for_status()
    dest.write_bytes(response.content)
    return dest


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(prog="mvbaseline")
    sub = parser.add_subparsers(dest="command", required=True)
    f = sub.add_parser("fetch", help="download a raw dataset")
    f.add_argument("dataset", choices=sorted(SOURCES))
    f.add_argument("--force", action="store_true", help="re-download if present")
    args = parser.parse_args(argv)

    if args.command == "fetch":
        path = fetch(args.dataset, force=args.force)
        print(f"{args.dataset}: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
