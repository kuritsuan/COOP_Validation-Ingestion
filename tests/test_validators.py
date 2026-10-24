"""Tests for the validator interfaces and naming convention rule."""

from pathlib import Path

import pandas as pd

from src.metadata_client import FakeMetadataClient, MetadataClient
from src.validators import (
    APPROVED_DOMAINS,
    APPROVED_MODULES,
    validate_completeness,
    validate_cross_domain_joins,
    validate_data_dictionary_consistency,
    validate_dependencies,
    validate_domain,
    validate_existence,
    validate_glossary_uniqueness,
    validate_naming_convention,
)


FIXTURES = Path(__file__).parent / "fixtures"


def test_validate_naming_convention_accepts_valid_names():
    data = pd.DataFrame(
        {
            "table_name": ["customer_orders", "product_catalog"],
            "field_name": ["customer_id", "created_at"],
            "module": ["sales_data", "product_catalog"],
        }
    )

    assert validate_naming_convention(data) == []


def test_validate_naming_convention_reports_invalid_table_and_field_names():
    data = pd.DataFrame(
        {
            "table_name": ["customer orders", "CustomerOrders", "customer-orders", "customer.orders.extra"],
            "field_name": ["customer_id"] * 4,
            "module": ["sales_data"] * 4,
        }
    )

    assert validate_naming_convention(data) == [
        {
            "row": 0,
            "column": "table_name",
            "value": "customer orders",
            "severity": "error",
            "message": "table_name must use lowercase snake_case",
        },
        {
            "row": 1,
            "column": "table_name",
            "value": "CustomerOrders",
            "severity": "error",
            "message": "table_name must use lowercase snake_case",
        },
        {
            "row": 2,
            "column": "table_name",
            "value": "customer-orders",
            "severity": "error",
            "message": "table_name must use lowercase snake_case",
        },
        {
            "row": 3,
            "column": "table_name",
            "value": "customer.orders.extra",
            "severity": "error",
            "message": "table_name must use lowercase snake_case",
        },
    ]


def test_validate_naming_convention_accepts_qualified_table_names():
    data = pd.DataFrame(
        {
            "table_name": ["edp_datahub_t4.t4_chr_collateral_haricut_review_monthly_report"],
            "field_name": ["review_month"],
            "module": ["collateral_review"],
        }
    )

    assert validate_naming_convention(data) == []


def test_validate_naming_convention_ignores_empty_values_for_constraints_rule():
    data = pd.DataFrame(
        {
            "table_name": [None],
            "field_name": [""],
            "module": [pd.NA],
        }
    )

    assert validate_naming_convention(data) == []


def test_validate_naming_convention_accepts_template_column_headers():
    data = pd.DataFrame(
        {
            "Table Name": ["customer_orders"],
            "Field Name": ["customer_id"],
            "Module": ["sales_data"],
        }
    )

    assert validate_naming_convention(data) == []


def test_validate_domain_accepts_all_approved_values():
    data = pd.DataFrame(
        {
            "domain": sorted(APPROVED_DOMAINS),
            "module": sorted(APPROVED_MODULES),
        }
    )

    assert validate_domain(data) == []


def test_validate_domain_reports_unapproved_domain_and_module():
    data = pd.DataFrame(
        {
            "domain": ["sales", "unknown_domain"],
            "module": ["unknown_module", "sales_data"],
        }
    )

    assert validate_domain(data) == [
        {
            "row": 1,
            "column": "domain",
            "value": "unknown_domain",
            "severity": "error",
            "message": "unknown_domain is not an approved domain",
        },
        {
            "row": 0,
            "column": "module",
            "value": "unknown_module",
            "severity": "error",
            "message": "unknown_module is not an approved module",
        },
    ]


def test_validate_domain_ignores_empty_values_for_constraints_rule():
    data = pd.DataFrame({"domain": [None], "module": [""]})

    assert validate_domain(data) == []


def test_validate_domain_accepts_column_header_variations():
    data = pd.DataFrame(
        {
            "Domain": ["sales"],
            "Glossary Domain": ["catalog"],
            "Module": ["sales_data"],
        }
    )

    assert validate_domain(data) == []


def test_domain_fixture_workbooks_have_expected_results():
    valid = pd.read_excel(FIXTURES / "valid_domain.xlsx", sheet_name="Table List")
    invalid = pd.read_excel(FIXTURES / "invalid_domain.xlsx", sheet_name="Table List")

    assert validate_domain(valid) == []
    assert len(validate_domain(invalid)) == 4


def test_fixture_workbooks_have_expected_validation_results():
    valid_detail = pd.read_excel(FIXTURES / "valid_model.xlsx", sheet_name="Table Detail")
    valid_tables = pd.read_excel(FIXTURES / "valid_model.xlsx", sheet_name="Table List")
    invalid_detail = pd.read_excel(FIXTURES / "invalid_naming.xlsx", sheet_name="Table Detail")

    assert validate_naming_convention(valid_detail) == []
    assert validate_naming_convention(valid_tables) == []
    assert len(validate_naming_convention(invalid_detail)) == 7


def test_metadata_client_is_abstract():
    assert MetadataClient.__abstractmethods__ == {"table_exists", "column_exists"}


def test_fake_metadata_client_checks_existing_tables():
    client = FakeMetadataClient({"customer_orders"})

    assert client.table_exists("customer_orders") is True
    assert client.table_exists("missing_orders") is False
    assert client.column_exists("customer_orders", "order_id") is False


def test_validate_domain_returns_list():
    assert isinstance(validate_domain(pd.DataFrame()), list)


def test_validate_dependencies_returns_list():
    assert isinstance(validate_dependencies(pd.DataFrame()), list)


def test_validate_cross_domain_joins_returns_list():
    assert isinstance(validate_cross_domain_joins(pd.DataFrame()), list)


def test_validate_existence_returns_list():
    assert isinstance(validate_existence(pd.DataFrame()), list)


def test_validate_completeness_returns_list():
    constraints = pd.DataFrame(
        {
            "Table": ["t_table_list"],
            "Column": ["Table Name"],
            "Required": [True],
        }
    )

    assert isinstance(validate_completeness(pd.DataFrame(), constraints), list)


def test_validate_completeness_accepts_filled_required_fields():
    data = pd.DataFrame(
        {
            "Table Name": ["customer_orders"],
            "Tier": [4],
            "Type": ["Report"],
        }
    )
    constraints = pd.DataFrame(
        {
            "Table": ["t_table_list", "t_table_list", "t_table_list"],
            "Column": ["Table Name", "Tier", "Type"],
            "Required": [True, True, True],
        }
    )

    assert validate_completeness(data, constraints) == []


def test_validate_completeness_reports_missing_required_values():
    data = pd.DataFrame(
        {
            "Table Name": ["customer_orders", ""],
            "Tier": [4, None],
            "Type": ["Report", "Report"],
        }
    )
    constraints = pd.DataFrame(
        {
            "Table": ["t_table_list", "t_table_list", "t_table_list"],
            "Column": ["Table Name", "Tier", "Type"],
            "Required": [True, True, True],
        }
    )

    assert validate_completeness(data, constraints) == [
        {
            "row": 1,
            "column": "Table Name",
            "value": None,
            "severity": "error",
            "message": "Table Name is required",
        },
        {
            "row": 1,
            "column": "Tier",
            "value": None,
            "severity": "error",
            "message": "Tier is required",
        },
    ]


def test_validate_completeness_ignores_empty_optional_fields():
    data = pd.DataFrame({"Table Name": ["customer_orders"], "Description": [None]})
    constraints = pd.DataFrame(
        {
            "Table": ["t_table_list", "t_table_list"],
            "Column": ["Table Name", "Description"],
            "Required": [True, False],
        }
    )

    assert validate_completeness(data, constraints) == []


def test_completeness_fixture_workbooks_have_expected_results():
    valid = pd.read_excel(FIXTURES / "valid_completeness.xlsx", sheet_name="Table List")
    valid_constraints = pd.read_excel(FIXTURES / "valid_completeness.xlsx", sheet_name="constraints")
    invalid = pd.read_excel(FIXTURES / "invalid_completeness.xlsx", sheet_name="Table List")
    invalid_constraints = pd.read_excel(FIXTURES / "invalid_completeness.xlsx", sheet_name="constraints")

    assert validate_completeness(valid, valid_constraints) == []
    assert len(validate_completeness(invalid, invalid_constraints)) == 4


def test_validate_glossary_uniqueness_returns_list():
    assert isinstance(validate_glossary_uniqueness(pd.DataFrame()), list)


def test_validate_data_dictionary_consistency_returns_list():
    assert isinstance(validate_data_dictionary_consistency(pd.DataFrame()), list)