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
