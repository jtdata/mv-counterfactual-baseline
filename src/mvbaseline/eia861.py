"""Form EIA-861 utility data, read in two stages (ADR-0009).

Stage 2 of ADR-0009 is a feasibility check that may read only design-stage
fields: utility identifier and name, state, year, ownership, the form part,
service type and EIA's observed-or-imputed flag, and customer counts. It must
not read sales or revenue. `read_design_fields` enforces that at read time:
the column indices for sales and revenue are never requested from the
workbook, so no sales figure exists in memory, let alone on screen.

Sales are read by a separate function, added only after the treated and
comparison lists are frozen in `mvbaseline.config` by a commit.

Files are the EIA-861 annual zips unpacked to `data/raw/eia861/<year>/`, the
reformatted files for 1990 to 2011 and the standard files from 2012. Each
`Sales_Ult_Cust_<year>.xlsx` has three header rows: customer class, measure
(Revenues, Sales, Customers) and units. Columns are located by those labels,
not by position, because the identifier columns change across years.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import openpyxl
import pandas as pd

from mvbaseline.config import PATHS

RAW = PATHS.raw / "eia861"

#: Identifier columns, by the label in the third header row, mapped to the
#: names used here. Not every year has every column.
IDENTIFIERS = {
    "data year": "year",
    "utility number": "utility_number",
    "utility name": "utility_name",
    "part": "part",
    "service type": "service_type",
    "service_type": "service_type",
    "state": "state",
    "ownership": "ownership",
}

#: Customer classes whose counts are design-stage fields.
CLASSES = ("residential", "commercial", "industrial", "total")


def sales_file(year: int, raw: Path = RAW) -> Path:
    """The `Sales_Ult_Cust` workbook for one year, wherever the zip put it.

    EIA ships 2013 and 2014 as `.xls`; every other year is `.xlsx`.
    """
    matches = [
        p
        for p in (raw / str(year)).rglob(f"Sales_Ult_Cust_{year}.xls*")
        if p.suffix.lower() in (".xls", ".xlsx")
    ]
    if len(matches) != 1:
        raise FileNotFoundError(f"expected one Sales_Ult_Cust_{year} workbook, found {matches}")
    return matches[0]


def _sheet_rows(path: Path, sheet: str):
    """Yield the rows of one sheet as tuples, for `.xlsx` and `.xls` alike.

    `.xls` needs `xlrd`, which loads the sheet whole; only the design-stage
    columns chosen by `design_columns` are ever taken out of each row.
    """
    if path.suffix.lower() == ".xls":
        import xlrd

        book = xlrd.open_workbook(path, on_demand=True)
        try:
            frame = book.sheet_by_name(sheet)
            for i in range(frame.nrows):
                yield tuple(None if v == "" else v for v in frame.row_values(i))
        finally:
            book.release_resources()
        return
    workbook = openpyxl.load_workbook(path, read_only=True)
    try:
        yield from workbook[sheet].iter_rows(values_only=True)
    finally:
        workbook.close()


def _label(value: object) -> str:
    return "" if value is None else " ".join(str(value).split()).strip().lower()


def design_columns(header_rows: list[tuple], *, include_sales: bool = False) -> dict[int, str]:
    """Map column index to field name for design-stage fields only.

    With `include_sales=True`, each class's sales column is added as well. That
    is only ever passed by `read_sales_fields`, after the stage-2 commit.

    `header_rows` are the workbook's first three rows. Class labels in the
    first row are carried right across their measures. A column is kept if it
    is an identifier, the data-type flag, or a class's customer count; sales
    and revenue columns are never returned.
    """
    top, measure, unit = (list(r) for r in header_rows[:3])
    width = max(len(top), len(measure), len(unit))
    top += [None] * (width - len(top))
    measure += [None] * (width - len(measure))
    unit += [None] * (width - len(unit))
    columns: dict[int, str] = {}
    current_class = ""
    for i in range(width):
        if _label(top[i]):
            current_class = _label(top[i])
        name = _label(unit[i])
        if name.startswith("data type"):
            columns[i] = "data_type"
        elif name in IDENTIFIERS:
            columns[i] = IDENTIFIERS[name]
        elif _label(measure[i]) == "customers" and current_class in CLASSES:
            columns[i] = f"{current_class}_customers"
        elif include_sales and _label(measure[i]) == "sales" and current_class in CLASSES:
            columns[i] = f"{current_class}_sales"
    return columns


def read_design_fields(
    year: int, state: str = "WA", raw: Path = RAW, *, include_sales: bool = False
) -> pd.DataFrame:
    """One year's design-stage fields for one state, sales and revenue never read.

    Returns one row per utility row in the `States` sheet for `state`, with
    whichever identifier columns that year carries and the customer count for
    each class. A year without a `data_type` column gets none: the flag starts
    in 2006 in the reformatted files.
    """
    rows = _sheet_rows(sales_file(year, raw), "States")
    header = [next(rows) for _ in range(3)]
    columns = design_columns(header, include_sales=include_sales)
    if "state" not in columns.values() or "utility_number" not in columns.values():
        raise ValueError(f"{year}: could not find the state and utility number columns")
    state_index = next(i for i, name in columns.items() if name == "state")
    records = []
    for row in rows:
        if state_index >= len(row) or row[state_index] != state:
            continue
        records.append({name: row[i] if i < len(row) else None for i, name in columns.items()})
    frame = pd.DataFrame(records)
    if frame.empty:
        return frame
    frame["year"] = year
    frame["utility_number"] = pd.to_numeric(frame["utility_number"], errors="coerce").astype(
        "Int64"
    )
    for name in frame.columns:
        if name.endswith(("_customers", "_sales")):
            frame[name] = pd.to_numeric(frame[name], errors="coerce")
    return frame


#: Ownership types that are not distribution utilities: they sell energy over
#: someone else's wires, or sit behind a customer's meter. Excluded by the
#: stage-2 amendment to ADR-0009.
NOT_DISTRIBUTION = frozenset(
    {"Retail Power Marketer", "Power Marketer", "Wholesale Power Marketer", "Behind the Meter"}
)

#: Service types that represent a utility's own distribution customers. From
#: 2006 EIA splits retail choice into energy-only and delivery-only rows; the
#: delivery row is the wires utility, the energy row the supplier. Years before
#: the split have no service type, and their single row is kept.
DISTRIBUTION_SERVICE = frozenset({"Bundled", "Delivery"})


def distribution_rows(design: pd.DataFrame) -> pd.DataFrame:
    """Rows that belong to a distribution utility's own customers."""
    service = design["service_type"] if "service_type" in design else pd.Series(index=design.index)
    owner = design["ownership"] if "ownership" in design else pd.Series(index=design.index)
    keep = ~owner.isin(NOT_DISTRIBUTION) & (service.isna() | service.isin(DISTRIBUTION_SERVICE))
    return design[keep]


def design_stage_selection(
    design: pd.DataFrame,
    *,
    threshold: int,
    reference_year: int,
    baseline_end: int,
    reporting_years: list[int],
    earliest_start: int,
    latest_start: int,
    minimum_customers: int,
    minimum_comparison: int,
    merged: set[int],
) -> dict:
    """Apply ADR-0009's design-stage rules mechanically. Reads no sales.

    `design` is the output of `read_design_fields` for every year. Returns the
    treated and comparison utility numbers, the baseline start year, and the
    utilities excluded at each rule with the reason, so every exclusion can be
    listed. Raises if fewer than `minimum_comparison` comparison utilities
    survive from any allowed start year, which is ADR-0009's stopping rule.
    """
    rows = distribution_rows(design)
    flag = rows["data_type"] if "data_type" in rows else pd.Series(index=rows.index)
    per_year = (
        rows.assign(imputed=flag.eq("I"))
        .groupby(["utility_number", "year"])
        .agg(
            total=("total_customers", "sum"),
            residential=("residential_customers", "sum"),
            imputed=("imputed", "any"),
        )
        .reset_index()
    )
    total = per_year.pivot_table(
        index="utility_number", columns="year", values="total", aggfunc="first"
    )
    residential = per_year.pivot_table(
        index="utility_number", columns="year", values="residential", aggfunc="first"
    )
    imputed = per_year.pivot_table(
        index="utility_number", columns="year", values="imputed", aggfunc="first"
    )
    imputed = imputed.fillna(False).astype(bool)

    present = total.index[total[reference_year].notna()] if reference_year in total else []
    later = [y for y in total.columns if y >= reference_year]
    treated = [u for u in present if total.loc[u, reference_year] > threshold]
    crossed = [u for u in present if u not in treated and (total.loc[u, later] > threshold).any()]
    small = [u for u in present if u not in treated and u not in crossed]
    too_small = [u for u in small if total.loc[u, reference_year] < minimum_customers]
    small = [u for u in small if u not in too_small]

    def complete(unit: int, start: int) -> bool:
        years = [*range(start, baseline_end + 1), *reporting_years]
        values = residential.reindex(index=[unit], columns=years).iloc[0]
        flagged = imputed.reindex(index=[unit], columns=reporting_years, fill_value=False).iloc[0]
        return bool((values > 0).all() and not flagged.any())

    start = None
    for candidate in range(earliest_start, latest_start + 1):
        survivors = [u for u in small if u not in merged and complete(u, candidate)]
        if len(survivors) >= minimum_comparison:
            start = candidate
            break
    if start is None:
        raise ValueError("stopping rule: too few comparison utilities from any allowed start")

    excluded: dict[int, str] = {}
    for u in crossed:
        excluded[int(u)] = "crossed the threshold after the reference year"
    for u in too_small:
        excluded[int(u)] = f"fewer than {minimum_customers} Washington customers"
    final_treated, final_comparison = [], []
    for group, out in ((treated, final_treated), (small, final_comparison)):
        for u in group:
            if u in merged:
                excluded[int(u)] = "appears in an EIA mergers file"
            elif not complete(u, start):
                excluded[int(u)] = "incomplete, imputed or short-form in a panel year"
            else:
                out.append(int(u))
    return {
        "treated": sorted(final_treated),
        "comparison": sorted(final_comparison),
        "baseline_start": start,
        "excluded": dict(sorted(excluded.items())),
    }


def merged_utilities(raw: Path = RAW) -> set[int]:
    """Every utility number in any year's EIA mergers file. Mergers files hold no sales."""
    numbers: set[int] = set()
    for path in sorted(raw.rglob("[Mm]ergers_*.xls*")):
        frame = pd.read_excel(path, header=0)
        column = [c for c in frame.columns if "utility number" in str(c).lower()]
        if column:
            numbers |= set(pd.to_numeric(frame[column[0]], errors="coerce").dropna().astype(int))
    return numbers


def read_sales_fields(year: int, state: str = "WA", raw: Path = RAW) -> pd.DataFrame:
    """One year's design fields plus each class's sales, in megawatthours.

    Only for use after ADR-0009's stage-2 commit, which froze the groups
    before any sales figure was read.
    """
    return read_design_fields(year, state, raw, include_sales=True)


def utility_panel(
    units: Sequence[int], years: Sequence[int], state: str = "WA", raw: Path = RAW
) -> pd.DataFrame:
    """Residential and commercial sales and customers by utility and year.

    Distribution rows only (`distribution_rows`), summed within each
    utility-year, so a utility's bundled and delivery rows count together.

    Returns:
        One row per (utility_number, year) with `residential_sales`,
        `residential_customers`, `commercial_sales`, `commercial_customers`.
    """
    frames = [read_sales_fields(year, state, raw) for year in years]
    rows = distribution_rows(pd.concat(frames, ignore_index=True))
    rows = rows[rows["utility_number"].isin(list(units))]
    fields = [
        "residential_sales",
        "residential_customers",
        "commercial_sales",
        "commercial_customers",
    ]
    return rows.groupby(["utility_number", "year"])[fields].sum(min_count=1).reset_index()
