"""End-to-end tests for the state-aware validation pipeline."""

from dataclasses import replace
import json
from pathlib import Path
import shutil

import pandas as pd
from openpyxl import load_workbook

from main import ingest, ingest_glossary
from src.database_client import RegistryClient
from src.report import run_all_validators
from src.state import load_state


ROOT = Path(__file__).parents[1]
MIXED = ROOT / "mixed.xlsx"
STATE = load_state(ROOT / "state.json")


def _write_valid_workbook(path: Path) -> None:
    table_list = pd.DataFrame(
        {
            "Table Name": ["sales_orders"],
            "Tier": [1],
            "L1 Domain": ["sales"],
            "L2 Domain": ["catalog"],
            "L3 Domain": ["operations"],
            "Lineage": [None],
            "Table Owner": ["owner"],
            "Data Steward Role": ["steward"],
            "Type": ["Report"],
            "Module": ["sales_data"],
        }
    )
    table_detail = pd.DataFrame(
        {
            "Table Name": ["sales_orders"],
            "Field Name": ["order_id"],
            "Business Term": ["Order ID"],
            "Description": ["Order identifier"],
            "Data Type": ["VARCHAR"],
            "Masking Required": [False],
            "Is Primary Key": [True],
            "Is Partition Key": [False],
            "Is Nullable": [False],
            "Glossary Domain": ["sales_catalog_operations"],
            "L1 Domain": ["sales"],
            "L2 Domain": ["catalog"],
            "L3 Domain": ["operations"],
        }
    )
    glossary = pd.DataFrame(
        {
            "Field Name": ["order_id"],
            "Business Term": ["Order ID"],
            "Description": ["Order identifier"],
            "Glossary Domain": ["sales_catalog_operations"],
        }
    )
    constraints = pd.DataFrame(
        {
            "Table": [
                "t_table_list", "t_table_list", "t_table_list", "t_table_list",
                "t_table_list", "t_table_list", "t_table_list",
                "t_table_detail", "t_table_detail", "t_table_detail", "t_table_detail",
                "t_table_detail", "t_table_detail", "t_table_detail", "t_table_detail",
                "t_table_detail",
            ],
            "Column": [
                "Domain Name", "Model Name", "Table Name", "Tier", "Data Owner Role",
                "Data Steward Role", "Type", "Table Name", "Field Name", "Description",
                "Data Type", "Masking Required", "Is Primary Key", "Is Partition Key",
                "Is Nullable", "Glossary Domain",
            ],
            "Required": [True] * 16,
            "Default Value": [None] * 16,
            "Expected Date type": ["str"] * 16,
        }
    )
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        table_detail.to_excel(writer, sheet_name="Table Detail", index=False)
        table_list.to_excel(writer, sheet_name="Table List", index=False)
        glossary.to_excel(writer, sheet_name="Glossary", index=False)
        constraints.to_excel(writer, sheet_name="constraints", index=False)


def test_mixed_workbook_produces_fuzzy_existence_suggestion(tmp_path):
    registry_path = tmp_path / "metadata_registry.json"
    errors = run_all_validators(MIXED, STATE, registry_path)

    suggestions = [error for error in errors if error.get("error_code") == "EX01" and "suggestion" in error]
    assert suggestions
    assert suggestions[0]["suggestion"] == "sales_orders_t1"


def test_below_threshold_lineage_reference_has_no_suggestion(tmp_path):
    workbook_path = tmp_path / "below_threshold.xlsx"
    shutil.copy(MIXED, workbook_path)
    workbook = load_workbook(workbook_path)
    worksheet = workbook["Table List"]
    lineage_column = next(cell.column for cell in worksheet[1] if cell.value == "Lineage")
    worksheet.cell(worksheet.max_row, lineage_column, "completely_unrelated_name")
    workbook.save(workbook_path)

    errors = run_all_validators(workbook_path, STATE, tmp_path / "metadata_registry.json")
    missing = [error for error in errors if error.get("value") == "completely_unrelated_name"]
    assert missing and "suggestion" not in missing[0]


def test_high_threshold_suppresses_suggestions(tmp_path):
    state = replace(STATE, fuzzy_match_threshold=0.99)
    errors = run_all_validators(MIXED, state, tmp_path / "metadata_registry.json")

    suggestions = [error for error in errors if error.get("error_code") == "EX01"]
    assert suggestions
    assert all("suggestion" not in error for error in suggestions)


def test_invalid_workbook_does_not_mutate_registry(tmp_path):
    registry_path = tmp_path / "metadata_registry.json"
    registry_path.write_text(json.dumps({"tables": {}, "glossary": {}}, indent=2) + "\n", encoding="utf-8")
    before = registry_path.read_bytes()
    errors = run_all_validators(MIXED, STATE, registry_path)

    assert errors
    assert registry_path.read_bytes() == before


def test_valid_workbook_ingests_tables_and_glossary(tmp_path):
    workbook_path = tmp_path / "valid.xlsx"
    registry_path = tmp_path / "metadata_registry.json"
    _write_valid_workbook(workbook_path)
    registry = RegistryClient(registry_path)
    errors = run_all_validators(workbook_path, STATE, registry_path)

    assert errors == []
    detail = pd.read_excel(workbook_path, sheet_name="Table Detail")
    table_list = pd.read_excel(workbook_path, sheet_name="Table List")
    glossary = pd.read_excel(workbook_path, sheet_name="Glossary")
    ingest(detail, registry, table_list)
    ingest_glossary(glossary, registry)

    reloaded = RegistryClient(registry_path)
    assert reloaded.table_exists("sales_orders")
    assert reloaded.column_exists("sales_orders", "order_id")
    assert reloaded.get_glossary("order_id", "sales_catalog_operations") == {
        "business_term": "Order ID",
        "description": "Order identifier",
    }
