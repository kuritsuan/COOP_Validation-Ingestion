"""Tests for the validator interfaces and naming convention rule."""

from pathlib import Path
import shutil

import pandas as pd

from src.database_client import DatabaseClient, FakeDatabaseClient, RegistryClient
from src.state import load_state
from main import ingest, ingest_glossary
from src.report import generate_report, get_error_code, run_all_validators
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
STATE = load_state(Path(__file__).parents[1] / "state.json")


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
            "error_code": "N01",
            "message": "table_name must use lowercase snake_case",
        },
        {
            "row": 1,
            "column": "table_name",
            "value": "CustomerOrders",
            "severity": "error",
            "error_code": "N01",
            "message": "table_name must use lowercase snake_case",
        },
        {
            "row": 2,
            "column": "table_name",
            "value": "customer-orders",
            "severity": "error",
            "error_code": "N01",
            "message": "table_name must use lowercase snake_case",
        },
        {
            "row": 3,
            "column": "table_name",
            "value": "customer.orders.extra",
            "severity": "error",
            "error_code": "N01",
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
            "L1 Domain": ["catalog", "finance", "operations", "sales"],
            "L2 Domain": ["catalog", "finance", "operations", "sales"],
            "L3 Domain": ["operations", "sales", "finance", "catalog"],
            "module": ["finance_data", "operations_data", "product_catalog", "sales_data"],
        }
    )

    assert validate_domain(data, STATE) == []


def test_validate_domain_reports_unapproved_domain_and_module():
    data = pd.DataFrame(
        {
            "L1 Domain": ["sales", "sales"],
            "L2 Domain": ["catalog", "unknown_domain"],
            "L3 Domain": ["operations", "finance"],
            "module": ["unknown_module", "sales_data"],
        }
    )

    assert validate_domain(data, STATE) == [
        {
            "row": 1,
            "column": "L2 Domain",
            "value": "unknown_domain",
            "severity": "error",
            "error_code": "D01",
            "message": "unknown_domain is not an approved L2 Domain",
        },
        {
            "row": 0,
            "column": "module",
            "value": "unknown_module",
            "severity": "error",
            "error_code": "D01",
            "message": "unknown_module is not an approved module",
        },
    ]


def test_validate_domain_ignores_empty_values_for_constraints_rule():
    data = pd.DataFrame({"domain": [None], "module": [""]})

    assert validate_domain(data, STATE) == []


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

    assert validate_domain(data, STATE) == []


def test_domain_fixture_workbooks_have_expected_results():
    valid = pd.read_excel(FIXTURES / "valid_domain.xlsx", sheet_name="Table List")
    invalid = pd.read_excel(FIXTURES / "invalid_domain.xlsx", sheet_name="Table List")

    assert validate_domain(valid, STATE) == []
    assert len(validate_domain(invalid, STATE)) == 2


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
    assert isinstance(validate_domain(pd.DataFrame(), STATE), list)


def test_validate_dependencies_returns_list():
    assert isinstance(validate_dependencies(pd.DataFrame(), STATE), list)


def test_validate_dependencies_accepts_lower_tier_dependencies():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a", "table_b", "table_c", "table_d"],
            "Tier": [1, 2, 3, 4],
            "Lineage": [None, "table_a", "table_b", "table_c"],
        }
    )

    assert validate_dependencies(data, STATE) == []


def test_validate_dependencies_allows_tier_three_to_depend_on_tier_three():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a", "table_b"],
            "Tier": [3, 3],
            "Lineage": [None, "table_a"],
        }
    )

    assert validate_dependencies(data, STATE) == []


def test_validate_dependencies_reports_tier_violation():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a", "table_b"],
            "Tier": [3, 4],
            "Lineage": ["table_b", None],
        }
    )

    assert validate_dependencies(data, STATE) == [
        {
            "row": 0,
            "column": "Lineage",
            "value": "table_b",
            "severity": "error",
            "error_code": "DEP01",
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

    results = validate_dependencies(data, STATE)

    assert {result["value"] for result in results} == {"table_a", "table_b"}
    cycle_results = [result for result in results if "circular" in result["message"]]
    assert {result["value"] for result in cycle_results} == {"table_a", "table_b"}
    assert all("circular dependency" in result["message"] for result in cycle_results)


def test_validate_dependencies_detects_column_level_cycle():
    data = pd.DataFrame(
        {
            "Table Name": ["schema.table_a", "schema.table_b", "schema.table_a"],
            "Field Name": ["field_x", "field_y", "other_field"],
            "Tier": [3, 3, 3],
            "Lineage": ["schema.table_b.field_y", "schema.table_a.field_x", None],
        }
    )
    original = data.copy(deep=True)

    errors = validate_dependencies(data, STATE)

    assert len(errors) == 2
    assert {error["row"] for error in errors} == {0, 1}
    assert {error["value"] for error in errors} == {"schema.table_a", "schema.table_b"}
    assert all(error["error_code"] == "DEP01" for error in errors)
    assert all(error["column"] == "Table Name" for error in errors)
    assert all("circular dependency" in error["message"] for error in errors)
    pd.testing.assert_frame_equal(data, original)


def test_validate_dependencies_resolves_table_level_lineage_to_detail_nodes():
    data = pd.DataFrame(
        {
            "Table Name": ["schema.table_a", "schema.table_b", "schema.table_b"],
            "Field Name": ["field_x", "field_y", "field_z"],
            "Tier": [3, 4, 4],
            "Lineage": ["schema.table_b", "schema.table_a.field_x", None],
        }
    )

    errors = validate_dependencies(data, STATE)

    tier_errors = [error for error in errors if "cannot depend on" in error["message"]]
    assert len(tier_errors) == 1
    assert tier_errors[0]["message"] == "schema.table_a (tier 3) cannot depend on schema.table_b (tier 4)"
    cycle_errors = [error for error in errors if "circular dependency" in error["message"]]
    assert {error["row"] for error in cycle_errors} == {0, 1}


def test_validate_dependencies_skips_empty_dependency_values():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a"],
            "Tier": [1],
            "Lineage": [None],
        }
    )

    assert validate_dependencies(data, STATE) == []


def test_validate_dependencies_ignores_unknown_upstream_tables():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a", "table_b"],
            "Tier": [1, 2],
            "Lineage": [None, "missing_table;table_a"],
        }
    )

    assert validate_dependencies(data, STATE) == []


def test_dependency_fixture_workbooks_have_expected_results():
    valid = pd.read_excel(FIXTURES / "valid_dependencies.xlsx", sheet_name="Table List")
    cycle = pd.read_excel(FIXTURES / "invalid_cycle.xlsx", sheet_name="Table List")
    tier = pd.read_excel(FIXTURES / "invalid_tier.xlsx", sheet_name="Table List")

    assert validate_dependencies(valid, STATE) == []
    cycle_results = validate_dependencies(cycle, STATE)
    assert {result["value"] for result in cycle_results if "circular" in result["message"]} == {
        "table_a",
        "table_b",
    }
    assert len(validate_dependencies(tier, STATE)) == 1


def test_validate_dependencies_parses_multiple_lineage_tables():
    data = pd.DataFrame(
        {
            "Table Name": ["table_a", "table_b", "table_c", "table_d"],
            "Tier": [1, 1, 1, 2],
            "Lineage": [None, None, None, "table_b;table_a;table_c"],
        }
    )

    assert validate_dependencies(data, STATE) == []


def test_validate_cross_domain_joins_returns_list():
    assert isinstance(validate_cross_domain_joins(pd.DataFrame(), STATE), list)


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

    assert validate_cross_domain_joins(data, STATE) == []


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

    assert validate_cross_domain_joins(data, STATE) == [
        {
            "row": 1,
            "column": "Lineage",
            "value": "sales_table",
            "severity": "error",
            "error_code": "X01",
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

    assert validate_cross_domain_joins(data, STATE) == []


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

    assert validate_cross_domain_joins(data, STATE) == []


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

    assert validate_cross_domain_joins(data, STATE) == []


def test_cross_domain_fixture_workbooks_have_expected_results():
    valid = pd.read_excel(FIXTURES / "valid_cross_domain.xlsx", sheet_name="Table List")
    invalid = pd.read_excel(FIXTURES / "invalid_cross_domain.xlsx", sheet_name="Table List")

    assert validate_cross_domain_joins(valid, STATE) == []
    assert len(validate_cross_domain_joins(invalid, STATE)) == 1


def test_validate_existence_accepts_current_file_lineage(tmp_path):
    registry_path = tmp_path / "metadata_registry.json"
    data = pd.DataFrame({"Table Name": ["customer_orders", "product_catalog"], "Lineage": [None, "customer_orders"]})
    client = RegistryClient(registry_path)
    assert validate_existence(data, client, STATE) == []


def test_validate_existence_accepts_registry_lineage(tmp_path):
    registry_path = tmp_path / "metadata_registry.json"
    registry_path.write_text('{"tables": {"customer_orders": []}}', encoding="utf-8")
    data = pd.DataFrame({"Table Name": ["product_catalog"], "Lineage": ["customer_orders"]})
    assert validate_existence(data, RegistryClient(registry_path), STATE) == []


def test_validate_existence_reports_missing_lineage(tmp_path):
    data = pd.DataFrame({"Table Name": ["product_catalog"], "Lineage": ["missing_table"]})
    assert validate_existence(data, RegistryClient(tmp_path / "metadata_registry.json"), STATE) == [
        {
            "row": 0,
            "column": "Lineage",
            "value": "missing_table",
            "severity": "error",
            "error_code": "EX01",
            "message": "Lineage reference missing_table does not exist in the current file or the metadata registry",
        }
    ]


def test_validate_existence_skips_empty_or_missing_columns(tmp_path):
    registry = RegistryClient(tmp_path / "metadata_registry.json")
    assert validate_existence(pd.DataFrame({"Table Name": ["table_a"], "Lineage": [None]}), registry, STATE) == []
    assert validate_existence(pd.DataFrame({"Table Name": ["table_a"]}), registry, STATE) == []
    assert validate_existence(pd.DataFrame({"Lineage": ["missing_table"]}), registry, STATE) == []


def test_ingest_updates_registry(tmp_path):
    registry = RegistryClient(tmp_path / "metadata_registry.json")
    data = pd.DataFrame({"Table Name": ["customer_orders", "customer_orders"], "Field Name": ["order_id", "customer_id"]})
    table_list = pd.DataFrame({"Table Name": ["product_catalog"]})
    ingest(data, registry, table_list)
    reloaded = RegistryClient(tmp_path / "metadata_registry.json")
    assert reloaded.table_exists("customer_orders")
    assert reloaded.column_exists("customer_orders", "order_id")
    assert reloaded.column_exists("customer_orders", "customer_id")
    assert reloaded.table_exists("product_catalog")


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
            "error_code": "C01",
            "message": "Table Name is required",
        },
        {
            "row": 1,
            "column": "Tier",
            "value": None,
            "severity": "error",
            "error_code": "C01",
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


def test_validate_glossary_uniqueness_accepts_unique_terms():
    data = pd.DataFrame(
        {
            "Field Name": ["order_id", "customer_id"],
            "Business Term": ["Order ID", "Customer ID"],
            "Description": ["Order identifier", "Customer identifier"],
            "Glossary Domain": ["l1013_l2026_rmcdsd", "l1013_l2026_rmcdsd"],
        }
    )

    assert validate_glossary_uniqueness(data) == []


def test_validate_glossary_uniqueness_reports_duplicate_terms_in_domain():
    data = pd.DataFrame(
        {
            "Field Name": ["order_id", "order_number", "customer_id"],
            "Business Term": ["Order ID", "Order ID", "Order ID"],
            "Description": ["First", "Second", "Other domain"],
            "Glossary Domain": ["l1013_l2026_rmcdsd", "l1013_l2026_rmcdsd", "other_domain"],
        }
    )

    assert validate_glossary_uniqueness(data) == [
        {
            "row": 0,
            "column": "Business Term",
            "value": "Order ID",
            "severity": "error",
            "error_code": "G01",
            "message": "Glossary term Order ID appears more than once in domain l1013_l2026_rmcdsd",
        },
        {
            "row": 1,
            "column": "Business Term",
            "value": "Order ID",
            "severity": "error",
            "error_code": "G01",
            "message": "Glossary term Order ID appears more than once in domain l1013_l2026_rmcdsd",
        },
    ]


def test_validate_glossary_uniqueness_allows_same_term_in_different_domains():
    data = pd.DataFrame(
        {
            "Business Term": ["Order ID", "Order ID"],
            "Glossary Domain": ["sales_domain", "risk_domain"],
        }
    )

    assert validate_glossary_uniqueness(data) == []


def test_validate_glossary_uniqueness_handles_empty_data():
    assert validate_glossary_uniqueness(pd.DataFrame()) == []


def test_validate_glossary_uniqueness_handles_missing_columns():
    assert validate_glossary_uniqueness(pd.DataFrame({"Business Term": ["Order ID"]})) == []
    assert validate_glossary_uniqueness(pd.DataFrame({"Glossary Domain": ["sales_domain"]})) == []


def test_validate_data_dictionary_consistency_returns_no_errors_for_matching_data(tmp_path):
    detail = pd.DataFrame({
        "Field Name": ["order_id"], "L1 Domain": ["sales"], "L2 Domain": ["catalog"],
        "L3 Domain": ["operations"], "Business Term": ["Order ID"], "Description": ["Identifier"],
    })
    glossary = pd.DataFrame({"Field Name": ["order_id"], "Business Term": ["Order ID"], "Description": ["Identifier"], "Glossary Domain": ["sales_catalog_operations"]})
    assert validate_data_dictionary_consistency(detail, glossary, RegistryClient(tmp_path / "registry.json")) == []


def test_validate_data_dictionary_consistency_reports_business_term_difference(tmp_path):
    detail = pd.DataFrame({"Field Name": ["order_id"], "L1 Domain": ["sales"], "L2 Domain": ["catalog"], "L3 Domain": ["operations"], "Business Term": ["Wrong"], "Description": ["Identifier"]})
    glossary = pd.DataFrame({"Field Name": ["order_id"], "Business Term": ["Order ID"], "Description": ["Identifier"], "Glossary Domain": ["sales_catalog_operations"]})
    errors = validate_data_dictionary_consistency(detail, glossary, RegistryClient(tmp_path / "registry.json"))
    assert errors[0]["column"] == "Business Term"


def test_validate_data_dictionary_consistency_reports_description_difference(tmp_path):
    detail = pd.DataFrame({"Field Name": ["order_id"], "L1 Domain": ["sales"], "L2 Domain": ["catalog"], "L3 Domain": ["operations"], "Business Term": ["Order ID"], "Description": ["Wrong"]})
    glossary = pd.DataFrame({"Field Name": ["order_id"], "Business Term": ["Order ID"], "Description": ["Identifier"], "Glossary Domain": ["sales_catalog_operations"]})
    errors = validate_data_dictionary_consistency(detail, glossary, RegistryClient(tmp_path / "registry.json"))
    assert errors[0]["column"] == "Description"


def test_validate_data_dictionary_consistency_accepts_registry_truth(tmp_path):
    registry = RegistryClient(tmp_path / "registry.json")
    registry.register_glossary("order_id", "sales_catalog_operations", "Order ID", "Identifier")
    detail = pd.DataFrame({"Field Name": ["order_id"], "L1 Domain": ["sales"], "L2 Domain": ["catalog"], "L3 Domain": ["operations"], "Business Term": ["Order ID"], "Description": ["Identifier"]})
    glossary = pd.DataFrame(columns=["Field Name", "Business Term", "Description", "Glossary Domain"])
    assert validate_data_dictionary_consistency(detail, glossary, registry) == []


def test_validate_data_dictionary_consistency_reports_registry_difference(tmp_path):
    registry = RegistryClient(tmp_path / "registry.json")
    registry.register_glossary("order_id", "sales_catalog_operations", "Order ID", "Old")
    detail = pd.DataFrame({"Field Name": ["order_id"], "L1 Domain": ["sales"], "L2 Domain": ["catalog"], "L3 Domain": ["operations"], "Business Term": ["Order ID"], "Description": ["New"]})
    glossary = pd.DataFrame(columns=["Field Name", "Business Term", "Description", "Glossary Domain"])
    errors = validate_data_dictionary_consistency(detail, glossary, registry)
    assert errors[0]["column"] == "Description"


def test_validate_data_dictionary_consistency_handles_missing_columns(tmp_path):
    registry = RegistryClient(tmp_path / "registry.json")
    assert validate_data_dictionary_consistency(pd.DataFrame(), pd.DataFrame(), registry) == []


def test_ingest_glossary_updates_registry(tmp_path):
    registry = RegistryClient(tmp_path / "registry.json")
    glossary = pd.DataFrame({"Field Name": ["order_id"], "Business Term": ["Order ID"], "Description": ["Identifier"], "Glossary Domain": ["sales_catalog_operations"]})
    ingest_glossary(glossary, registry)
    assert RegistryClient(tmp_path / "registry.json").get_glossary("order_id", "sales_catalog_operations") == {
        "business_term": "Order ID", "description": "Identifier"
    }


def test_get_error_code_returns_validator_code():
    assert get_error_code({"error_code": "N01"}) == "N01"


def test_run_all_validators_collects_mixed_fixture_errors(tmp_path):
    workbook_path = tmp_path / "invalid_mixed.xlsx"
    shutil.copy(FIXTURES / "invalid_mixed.xlsx", workbook_path)
    errors = run_all_validators(workbook_path, STATE, tmp_path / "metadata_registry.json")

    assert errors
    assert {error["sheet"] for error in errors} >= {"Table List", "Table Detail", "Glossary"}
    assert {error["error_code"] for error in errors} >= {"N01", "DEP01", "X01", "C01", "G01", "DD01"}


def test_generate_report_highlights_and_adds_error_columns(tmp_path):
    workbook_path = tmp_path / "mixed.xlsx"
    output_path = tmp_path / "validation_report.xlsx"
    shutil.copy(Path(__file__).parents[1] / "mixed.xlsx", workbook_path)
    errors = run_all_validators(workbook_path, STATE, tmp_path / "metadata_registry.json")
    generate_report(workbook_path, errors, output_path)

    from openpyxl import load_workbook

    workbook = load_workbook(output_path)
    for sheet_name in ("Table List", "Table Detail", "Glossary"):
        worksheet = workbook[sheet_name]
        headers = [cell.value for cell in worksheet[1]]
        assert "Error Codes" in headers
        assert "Error Description" in headers
        assert "Suggestion" in headers
        assert "Suggestion Similarity (%)" in headers
    assert any(
        cell.fill.fgColor.rgb in {"00FFC7CE", "00FFEB9C"}
        for worksheet in workbook.worksheets
        for row in worksheet.iter_rows()
        for cell in row
    )
    table_list = workbook["Table List"]
    headers = {cell.value: cell.column for cell in table_list[1]}
    suggestions = [
        table_list.cell(row, headers["Suggestion"]).value
        for row in range(2, table_list.max_row + 1)
    ]
    similarities = [
        table_list.cell(row, headers["Suggestion Similarity (%)"]).value
        for row in range(2, table_list.max_row + 1)
    ]
    assert "sales_orders_t1" in suggestions
    assert any(value and value.endswith("%") for value in similarities)
    assert workbook["Validation Summary"]["B2"].value == "FAIL"
    assert workbook["Validation Summary"]["B3"].value > 0