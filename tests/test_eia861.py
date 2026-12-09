from mvbaseline.eia861 import design_columns

HEADER_2006 = [
    (
        "Utility Characteristics",
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        "RESIDENTIAL",
        None,
        None,
        "COMMERCIAL",
        None,
        None,
        "TOTAL",
        None,
        None,
    ),
    (
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        "Revenues",
        "Sales",
        "Customers",
        "Revenues",
        "Sales",
        "Customers",
        "Revenues",
        "Sales",
        "Customers",
    ),
    (
        "Data Year",
        "Utility Number",
        "Utility Name",
        "Part",
        "Service Type",
        "Data Type\nO = Observed\nI = Imputed",
        "State",
        "Ownership",
        "Thousand Dollars",
        "Megawatthours",
        "Count",
        "Thousand Dollars",
        "Megawatthours",
        "Count",
        "Thousand Dollars",
        "Megawatthours",
        "Count",
    ),
]

HEADER_1990 = [
    (None, None, None, None, "RESIDENTIAL", None, None, "TOTAL", None, None),
    (None, None, None, None, "Revenues", "Sales", "Customers", "Revenues", "Sales", "Customers"),
    (
        "Data Year",
        "Utility Number",
        "Utility Name",
        "State",
        "Thousand Dollars",
        "Megawatthours",
        "Count",
        "Thousand Dollars",
        "Megawatthours",
        "Count",
    ),
]


def test_design_columns_never_include_sales_or_revenue():
    columns = design_columns(HEADER_2006)
    for index in columns:
        assert HEADER_2006[1][index] not in ("Sales", "Revenues")
    assert set(columns.values()) == {
        "year",
        "utility_number",
        "utility_name",
        "part",
        "service_type",
        "data_type",
        "state",
        "ownership",
        "residential_customers",
        "commercial_customers",
        "total_customers",
    }


def test_customer_columns_follow_their_class_label():
    columns = design_columns(HEADER_2006)
    assert columns[10] == "residential_customers"
    assert columns[13] == "commercial_customers"
    assert columns[16] == "total_customers"


def test_early_years_without_part_or_flag_still_map():
    columns = design_columns(HEADER_1990)
    assert set(columns.values()) == {
        "year",
        "utility_number",
        "utility_name",
        "state",
        "residential_customers",
        "total_customers",
    }
    assert 5 not in columns and 8 not in columns


def _design(rows):
    import pandas as pd

    return pd.DataFrame(
        rows,
        columns=[
            "utility_number",
            "year",
            "total_customers",
            "residential_customers",
            "data_type",
            "service_type",
            "ownership",
        ],
    )


def _years(unit, total, residential=None, years=range(2000, 2013), **extra):
    residential = total if residential is None else residential
    return [
        (
            unit,
            y,
            total,
            residential,
            extra.get("flag", {}).get(y, "O"),
            "Bundled",
            extra.get("owner", "Municipal"),
        )
        for y in years
    ]


SELECTION = dict(
    threshold=25_000,
    reference_year=2006,
    baseline_end=2006,
    reporting_years=[2010, 2011, 2012],
    earliest_start=2000,
    latest_start=2002,
    minimum_customers=1_000,
    minimum_comparison=2,
    merged=set(),
)


def test_selection_splits_on_the_reference_year_and_applies_every_rule():
    from mvbaseline.eia861 import design_stage_selection

    rows = (
        _years(1, 30_000)
        + _years(2, 5_000)
        + _years(3, 6_000)
        + _years(4, 7_000)
        + _years(5, 500)  # under the minimum
        + _years(6, 20_000, years=range(2000, 2007))
        + [
            (6, y, 26_000, 26_000, "O", "Bundled", "Municipal") for y in range(2007, 2013)
        ]  # crosses later
        + _years(7, 8_000, flag={2011: "I"})  # imputed in a reporting year
        + _years(8, 9_000, owner="Retail Power Marketer")  # not a distribution utility
    )
    result = design_stage_selection(_design(rows), **SELECTION)
    assert result["treated"] == [1]
    assert result["comparison"] == [2, 3, 4]
    assert result["baseline_start"] == 2000
    assert result["excluded"][5].startswith("fewer than")
    assert result["excluded"][6].startswith("crossed")
    assert result["excluded"][7].startswith("incomplete")
    assert 8 not in result["excluded"] and 8 not in result["comparison"]


def test_merged_utilities_are_excluded_from_both_groups():
    from mvbaseline.eia861 import design_stage_selection

    rows = _years(1, 30_000) + _years(2, 5_000) + _years(3, 6_000) + _years(4, 7_000)
    result = design_stage_selection(_design(rows), **{**SELECTION, "merged": {1, 2}})
    assert result["treated"] == [] and result["comparison"] == [3, 4]
    assert result["excluded"][1] == result["excluded"][2] == "appears in an EIA mergers file"


def test_stopping_rule_raises_when_too_few_comparison_utilities_survive():
    import pytest

    from mvbaseline.eia861 import design_stage_selection

    rows = _years(1, 30_000) + _years(2, 5_000)
    with pytest.raises(ValueError, match="stopping rule"):
        design_stage_selection(_design(rows), **SELECTION)


def test_baseline_start_moves_later_only_as_far_as_needed():
    from mvbaseline.eia861 import design_stage_selection

    rows = (
        _years(1, 30_000)
        + _years(2, 5_000)
        + _years(3, 6_000, years=range(2001, 2013))  # starts in 2001
    )
    result = design_stage_selection(_design(rows), **SELECTION)
    assert result["baseline_start"] == 2001
    assert result["comparison"] == [2, 3]


def test_sales_columns_appear_only_when_asked_for():
    columns = design_columns(HEADER_2006, include_sales=True)
    assert columns[9] == "residential_sales"
    assert columns[12] == "commercial_sales"
    assert columns[15] == "total_sales"
    assert "residential_sales" not in design_columns(HEADER_2006).values()
    for index in columns:
        assert HEADER_2006[1][index] != "Revenues"
