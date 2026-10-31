"""Tests for the validator interfaces and naming convention rule."""

from pathlib import Path

import pandas as pd

from src.database_client import DatabaseClient, FakeDatabaseClient, RegistryClient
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
            "L1 Domain": sorted(APPROVED_DOMAINS),
            "L2 Domain": ["catalog", "finance", "operations", "sales"],
            "L3 Domain": ["operations", "sales", "finance", "catalog"],
            "module": sorted(APPROVED_MODULES),
        }
    )

    assert validate_domain(data) == []


def test_validate_domain_reports_unapproved_domain_and_module():
    data = pd.DataFrame(
        {
            "L1 Domain": ["sales", "sales"],
            "L2 Domain": ["catalog", "unknown_domain"],
            "L3 Domain": ["operations", "finance"],
            "module": ["unknown_module", "sales_data"],
        }
    )

    assert validate_domain(data) == [
        {
            "row": 1,
            "column": "L2 Domain",
            "value": "unknown_domain",
            "severity": "error",
            "message": "unknown_domain is not an approved L2 Domain",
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
            "L1 Domain": ["finance"],
            "L2 Domain": ["sales"],
            "L3 Domain": ["operations"],
        }
    )

    assert validate_domain(data) == []


def test_domain_fixture_workbooks_have_expected_results():
    valid = pd.read_excel(FIXTURES / "valid_domain.xlsx", sheet_name="Table List")
    invalid = pd.read_excel(FIXTURES / "invalid_domain.xlsx", sheet_name="Table List")

    assert validate_domain(valid) == []
    assert len(validate_domain(invalid)) == 2


def test_fixture_workbooks_have_expected_validation_results():
    valid_detail = pd.read_excel(FIXTURES / "valid_model.xlsx", sheet_name="Table Detail")
    valid_tables = pd.read_excel(FIXTURES / "valid_model.xlsx", sheet_name="Table List")
    invalid_detail = pd.read_excel(FIXTURES / "invalid_naming.xlsx", sheet_name="Table Detail")

    assert validate_naming_convention(valid_detail) == []
    assert validate_naming_convention(valid_tables) == []
    assert len(validate_naming_convention(invalid_detail)) == 7


def test_database_client_is_abstract():
    assert DatabaseClient.__abstractmethods__ == {"table_exists", "column_exists"}


def test_fake_database_client_checks_existing_tables():
    client = FakeDatabaseClient(
        {"customer_orders"},
        {"customer_orders": {"order_id"}},
    )

    assert client.table_exists("customer_orders") is True
    assert client.table_exists("missing_orders") is False
    assert client.column_exists("customer_orders", "order_id") is True
    assert client.column_exists("customer_orders", "missing_id") is False


def test_validate_domain_returns_list():
    assert isinstance(validate_domain(pd.DataFrame()), list)


def test_validate_dependencies_returns_list():
    assert isinstance(validate_dependencies(pd.DataFrame()), list)


def test_validate_dependencies_accepts_lower_tier_dependencies():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a", "table_b", "table_c", "table_d"],
            "Tier": [1, 2, 3, 4],
            "Lineage": [None, "table_a", "table_b", "table_c"],
        }
    )

    assert validate_dependencies(data) == []


def test_validate_dependencies_allows_tier_three_to_depend_on_tier_three():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a", "table_b"],
            "Tier": [3, 3],
            "Lineage": [None, "table_a"],
        }
    )

    assert validate_dependencies(data) == []


def test_validate_dependencies_reports_tier_violation():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a", "table_b"],
            "Tier": [3, 4],
            "Lineage": ["table_b", None],
        }
    )

    assert validate_dependencies(data) == [
        {
            "row": 0,
            "column": "Lineage",
            "value": "table_b",
            "severity": "error",
            "message": "table_a (tier 3) cannot depend on table_b (tier 4)",
        }
    ]


def test_validate_dependencies_tags_every_table_in_a_cycle():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a", "table_b", "table_c"],
            "Tier": [1, 1, 2],
            "Lineage": ["table_b", "table_a", "table_b"],
        }
    )

    results = validate_dependencies(data)

    assert {result["value"] for result in results} == {"table_a", "table_b"}
    cycle_results = [result for result in results if "circular" in result["message"]]
    assert {result["value"] for result in cycle_results} == {"table_a", "table_b"}
    assert all("circular dependency" in result["message"] for result in cycle_results)


def test_validate_dependencies_skips_empty_dependency_values():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a"],
            "Tier": [1],
            "Lineage": [None],
        }
    )

    assert validate_dependencies(data) == []


def test_validate_dependencies_ignores_unknown_upstream_tables():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a", "table_b"],
            "Tier": [1, 2],
            "Lineage": [None, "missing_table;table_a"],
        }
    )

    assert validate_dependencies(data) == []


def test_dependency_fixture_workbooks_have_expected_results():
    valid = pd.read_excel(FIXTURES / "valid_dependencies.xlsx", sheet_name="Table List")
    cycle = pd.read_excel(FIXTURES / "invalid_cycle.xlsx", sheet_name="Table List")
    tier = pd.read_excel(FIXTURES / "invalid_tier.xlsx", sheet_name="Table List")

    assert validate_dependencies(valid) == []
    cycle_results = validate_dependencies(cycle)
    assert {result["value"] for result in cycle_results if "circular" in result["message"]} == {
        "table_a",
        "table_b",
    }
    assert len(validate_dependencies(tier)) == 1


def test_validate_dependencies_parses_multiple_lineage_tables():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a", "table_b", "table_c", "table_d"],
            "Tier": [1, 1, 1, 2],
            "Lineage": [None, None, None, "table_b;table_a;table_c"],
        }
    )

    assert validate_dependencies(data) == []


def test_validate_cross_domain_joins_returns_list():
    assert isinstance(validate_cross_domain_joins(pd.DataFrame()), list)


def test_validate_cross_domain_joins_allows_tier_four_cross_domain_lineage():
    data = pd.DataFrame(
        {
            "Table Name": ["sales_table", "risk_table"],
            "Tier": [3, 4],
            "L1 Domain": ["sales", "finance"],
            "L2 Domain": ["catalog", "sales"],
            "L3 Domain": ["operations", "finance"],
            "Lineage": [None, "sales_table"],
        }
    )

    assert validate_cross_domain_joins(data) == []


def test_validate_cross_domain_joins_reports_forbidden_tier_three_join():
    data = pd.DataFrame(
        {
            "Table Name": ["sales_table", "risk_table"],
            "Tier": [3, 3],
            "L1 Domain": ["sales", "finance"],
            "L2 Domain": ["catalog", "catalog"],
            "L3 Domain": ["operations", "operations"],
            "Lineage": [None, "sales_table"],
        }
    )

    assert validate_cross_domain_joins(data) == [
        {
            "row": 1,
            "column": "Lineage",
            "value": "sales_table",
            "severity": "error",
            "message": "risk_table (tier 3) cannot join across domains with sales_table",
        }
    ]


def test_validate_cross_domain_joins_allows_same_domain_at_any_tier():
    data = pd.DataFrame(
        {
            "Table Name": ["sales_table_a", "sales_table_b"],
            "Tier": [3, 3],
            "L1 Domain": ["sales", "sales"],
            "L2 Domain": ["catalog", "catalog"],
            "L3 Domain": ["operations", "operations"],
            "Lineage": [None, "sales_table_a"],
        }
    )

    assert validate_cross_domain_joins(data) == []


def test_validate_cross_domain_joins_skips_empty_lineage():
    data = pd.DataFrame(
        {
            "Table Name": ["sales_table"],
            "Tier": [3],
            "L1 Domain": ["sales"],
            "L2 Domain": ["catalog"],
            "L3 Domain": ["operations"],
            "Lineage": [None],
        }
    )

    assert validate_cross_domain_joins(data) == []


def test_validate_cross_domain_joins_ignores_unknown_tables():
    data = pd.DataFrame(
        {
            "Table Name": ["risk_table"],
            "Tier": [3],
            "L1 Domain": ["finance"],
            "L2 Domain": ["sales"],
            "L3 Domain": ["operations"],
            "Lineage": ["missing_table"],
        }
    )

    assert validate_cross_domain_joins(data) == []


def test_cross_domain_fixture_workbooks_have_expected_results():
    valid = pd.read_excel(FIXTURES / "valid_cross_domain.xlsx", sheet_name="Table List")
    invalid = pd.read_excel(FIXTURES / "invalid_cross_domain.xlsx", sheet_name="Table List")

    assert validate_cross_domain_joins(valid) == []
    assert len(validate_cross_domain_joins(invalid)) == 1


def test_validate_existence_returns_list():
    assert isinstance(validate_existence(pd.DataFrame(), FakeDatabaseClient(set())), list)


def test_validate_existence_accepts_existing_tables_and_columns():
    data = pd.DataFrame(
        {
            "Table Name": ["customer_orders", "customer_orders"],
            "Field Name": ["order_id", "customer_id"],
        }
    )
    client = FakeDatabaseClient(
        {"customer_orders"},
        {"customer_orders": {"order_id", "customer_id"}},
    )

    assert validate_existence(data, client) == []


def test_validate_existence_reports_missing_table():
    data = pd.DataFrame({"Table Name": ["missing_orders"]})
    client = FakeDatabaseClient(set())

    assert validate_existence(data, client) == [
        {
            "row": 0,
            "column": "Table Name",
            "value": "missing_orders",
            "severity": "error",
            "message": "Table missing_orders does not exist in the database",
        }
    ]


def test_validate_existence_reports_missing_column():
    data = pd.DataFrame(
        {"Table Name": ["customer_orders"], "Field Name": ["missing_id"]}
    )
    client = FakeDatabaseClient(
        {"customer_orders"},
        {"customer_orders": {"order_id"}},
    )

    assert validate_existence(data, client) == [
        {
            "row": 0,
            "column": "Field Name",
            "value": "missing_id",
            "severity": "error",
            "message": "Column missing_id does not exist on table customer_orders in the database",
        }
    ]


def test_validate_existence_returns_no_errors_for_empty_data():
    client = FakeDatabaseClient(set())

    assert validate_existence(pd.DataFrame(), client) == []


def test_validate_existence_warns_for_registry_table_and_column(tmp_path):
    registry_path = tmp_path / "metadata_registry.json"
    registry_path.write_text(
        '{"tables": {"customer_orders": ["order_id"]}}',
        encoding="utf-8",
    )
    data = pd.DataFrame({"Table Name": ["customer_orders"], "Field Name": ["order_id"]})
    client = RegistryClient(registry_path)

    assert validate_existence(data, client) == [
        {
            "row": 0,
            "column": "Table Name",
            "value": "customer_orders",
            "severity": "warning",
            "message": "Table customer_orders already exists in the metadata registry",
        },
        {
            "row": 0,
            "column": "Field Name",
            "value": "order_id",
            "severity": "warning",
            "message": "Column order_id already exists on table customer_orders in the metadata registry",
        },
    ]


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