"""Tests for the validator interfaces and naming convention rule."""

from pathlib import Path

import pandas as pd

from src.metadata_client import FakeMetadataClient, MetadataClient
from src.validators import (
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


def test_validate_naming_convention_reports_spaces_uppercase_hyphens_and_periods():
    data = pd.DataFrame(
        {
            "table_name": ["customer orders", "CustomerOrders", "customer-orders", "customer.orders"],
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
            "value": "customer.orders",
            "severity": "error",
            "message": "table_name must use lowercase snake_case",
        },
    ]


def test_validate_naming_convention_reports_empty_values():
    data = pd.DataFrame(
        {
            "table_name": [None],
            "field_name": [""],
            "module": [pd.NA],
        }
    )

    assert validate_naming_convention(data) == [
        {
            "row": 0,
            "column": "table_name",
            "value": None,
            "severity": "error",
            "message": "table_name is required and must use snake_case",
        },
        {
            "row": 0,
            "column": "field_name",
            "value": None,
            "severity": "error",
            "message": "field_name is required and must use snake_case",
        },
        {
            "row": 0,
            "column": "module",
            "value": None,
            "severity": "error",
            "message": "module is required and must use snake_case",
        },
    ]


def test_validate_naming_convention_accepts_template_column_headers():
    data = pd.DataFrame(
        {
            "Table Name": ["customer_orders"],
            "Field Name": ["customer_id"],
            "Module": ["sales_data"],
        }
    )

    assert validate_naming_convention(data) == []


def test_fixture_workbooks_have_expected_validation_results():
    valid_detail = pd.read_excel(FIXTURES / "valid_model.xlsx", sheet_name="Table Detail")
    valid_tables = pd.read_excel(FIXTURES / "valid_model.xlsx", sheet_name="Table List")
    invalid_detail = pd.read_excel(FIXTURES / "invalid_naming.xlsx", sheet_name="Table Detail")

    assert validate_naming_convention(valid_detail) == []
    assert validate_naming_convention(valid_tables) == []
    assert len(validate_naming_convention(invalid_detail)) == 10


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
    assert isinstance(validate_completeness(pd.DataFrame()), list)


def test_validate_glossary_uniqueness_returns_list():
    assert isinstance(validate_glossary_uniqueness(pd.DataFrame()), list)


def test_validate_data_dictionary_consistency_returns_list():
    assert isinstance(validate_data_dictionary_consistency(pd.DataFrame()), list)