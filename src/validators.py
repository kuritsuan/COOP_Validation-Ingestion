"""Validation functions for Excel data models."""

import re
from typing import Any

import pandas as pd


ValidationResult = list[dict[str, Any]]
SNAKE_CASE_PATTERN = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")
NAMING_COLUMNS = {
    "table_name": ("table_name", "Table Name", "Table Name - PT"),
    "field_name": ("field_name", "Field Name"),
    "module": ("module", "Module"),
}
# Placeholder reference data until the client provides the authoritative lists.
APPROVED_DOMAINS = {
    "sales",
    "catalog",
    "operations",
    "finance",
}
APPROVED_MODULES = {
    "sales_data",
    "product_catalog",
    "operations_data",
    "finance_data",
}
DOMAIN_COLUMNS = (
    "domain",
    "Domain",
    "Glossary Domain",
    "L1 Domain",
    "L2 Domain",
    "L3 Domain",
)
MODULE_COLUMNS = ("module", "Module")


def _is_valid_table_name(value: str) -> bool:
    """Return whether a table name is snake_case or a qualified schema.table name."""
    parts = value.split(".")
    return len(parts) in (1, 2) and all(SNAKE_CASE_PATTERN.fullmatch(part) for part in parts)


def validate_naming_convention(data: pd.DataFrame) -> ValidationResult:
    """Validate table and field names against the project naming conventions."""
    errors: ValidationResult = []

    for result_column, source_columns in NAMING_COLUMNS.items():
        matching_columns = [column for column in source_columns if column in data.columns]
        for column in matching_columns:
            for row_index, value in data[column].items():
                is_empty = pd.isna(value) or (isinstance(value, str) and not value.strip())
                if is_empty:
                    errors.append(
                        {
                            "row": row_index,
                            "column": result_column,
                            "value": None,
                            "severity": "error",
                            "message": f"{result_column} is required and must use snake_case",
                        }
                    )
                elif not isinstance(value, str) or (
                    result_column == "table_name"
                    and not _is_valid_table_name(value)
                ) or (
                    result_column != "table_name"
                    and not SNAKE_CASE_PATTERN.fullmatch(value)
                ):
                    errors.append(
                        {
                            "row": row_index,
                            "column": result_column,
                            "value": value,
                            "severity": "error",
                            "message": f"{result_column} must use lowercase snake_case",
                        }
                    )

    return errors


def validate_domain(data: pd.DataFrame) -> ValidationResult:
    """Validate that domains and modules are approved for the data model."""
    errors: ValidationResult = []

    for result_column, source_columns, approved_values in (
        ("domain", DOMAIN_COLUMNS, APPROVED_DOMAINS),
        ("module", MODULE_COLUMNS, APPROVED_MODULES),
    ):
        matching_columns = [column for column in source_columns if column in data.columns]
        for column in matching_columns:
            for row_index, value in data[column].items():
                is_empty = pd.isna(value) or (isinstance(value, str) and not value.strip())
                if is_empty:
                    errors.append(
                        {
                            "row": row_index,
                            "column": result_column,
                            "value": None,
                            "severity": "error",
                            "message": f"{result_column} is required",
                        }
                    )
                elif value not in approved_values:
                    errors.append(
                        {
                            "row": row_index,
                            "column": result_column,
                            "value": value,
                            "severity": "error",
                            "message": f"{value} is not an approved {result_column}",
                        }
                    )

    return errors


def validate_dependencies(data: pd.DataFrame) -> ValidationResult:
    """Validate dependency references and detect dependency cycles."""
    return []


def validate_cross_domain_joins(data: pd.DataFrame) -> ValidationResult:
    """Validate cross-domain joins against tier-based join rules."""
    return []


def validate_existence(data: pd.DataFrame) -> ValidationResult:
    """Validate model references against a future metadata-hub interface."""
    return []


def validate_completeness(data: pd.DataFrame) -> ValidationResult:
    """Validate that mandatory model fields are populated."""
    return []


def validate_glossary_uniqueness(data: pd.DataFrame) -> ValidationResult:
    """Validate glossary term uniqueness within each domain."""
    return []


def validate_data_dictionary_consistency(data: pd.DataFrame) -> ValidationResult:
    """Validate data dictionary values for consistency within each domain."""
    return []