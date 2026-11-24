"""Validation aggregation and Excel report generation."""

from collections import defaultdict
from collections import Counter
from pathlib import Path
from typing import Any, Callable

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import PatternFill

from src.database_client import RegistryClient
from src.state import ValidationState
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

ERROR_CODE_BY_VALIDATOR = {
    "validate_naming_convention": "N01",
    "validate_domain": "D01",
    "validate_dependencies": "DEP01",
    "validate_cross_domain_joins": "X01",
    "validate_existence": "EX01",
    "validate_completeness": "C01",
    "validate_glossary_uniqueness": "G01",
    "validate_data_dictionary_consistency": "DD01",
}
COLUMN_ALIASES = {
    "table_name": ("Table Name", "table_name"),
    "field_name": ("Field Name", "field_name"),
    "domain": ("L1 Domain", "Domain", "domain"),
    "module": ("Module", "module"),
}
ERROR_FILL = PatternFill(fill_type="solid", fgColor="FFC7CE")
WARNING_FILL = PatternFill(fill_type="solid", fgColor="FFEB9C")


def get_error_code(error: dict[str, Any]) -> str:
    """Return the short report code associated with a validation error."""
    return str(error.get("error_code", ""))


def format_error_description(error: dict[str, Any]) -> str:
    """Format the base validation message for the report."""
    return str(error["message"])


def _run_validator(
    validator: Callable[..., list[dict[str, Any]]],
    data: pd.DataFrame,
    sheet_name: str,
    registry: RegistryClient,
    constraints: pd.DataFrame,
    state: ValidationState,
) -> list[dict[str, Any]]:
    if validator is validate_completeness:
        errors = validator(data, constraints)
    elif validator is validate_existence:
        errors = validator(data, registry, state)
    elif validator in (validate_domain, validate_dependencies, validate_cross_domain_joins):
        errors = validator(data, state)
    else:
        errors = validator(data)
    return [{**error, "sheet": sheet_name} for error in errors]


def run_all_validators(
    workbook_path: Path,
    state: ValidationState,
    registry_path: Path,
) -> list[dict[str, Any]]:
    """Run each validator against its appropriate workbook sheet."""
    workbook = pd.ExcelFile(workbook_path)
    registry = RegistryClient(registry_path)
    constraints = pd.read_excel(workbook, sheet_name="constraints")
    errors: list[dict[str, Any]] = []
    sheet_validators = {
        "Table List": (
            validate_naming_convention,
            validate_domain,
            validate_dependencies,
            validate_cross_domain_joins,
            validate_existence,
            validate_completeness,
        ),
        "Table Detail": (
            validate_naming_convention,
            validate_existence,
            validate_completeness,
        ),
        "Glossary": (validate_glossary_uniqueness,),
    }
    for sheet_name, validators in sheet_validators.items():
        data = pd.read_excel(workbook, sheet_name=sheet_name)
        for validator in validators:
            errors.extend(_run_validator(validator, data, sheet_name, registry, constraints, state))

    detail = pd.read_excel(workbook, sheet_name="Table Detail")
    glossary = pd.read_excel(workbook, sheet_name="Glossary")
    errors.extend(
        {
            **error,
            "sheet": "Table Detail",
        }
        for error in validate_data_dictionary_consistency(detail, glossary, registry)
    )
    return errors


def _worksheet_column(worksheet: Any, requested: str) -> int | None:
    headers = {cell.value: cell.column for cell in worksheet[1]}
    if requested in headers:
        return headers[requested]
    for alias in COLUMN_ALIASES.get(requested, ()):
        if alias in headers:
            return headers[alias]
    return None


def generate_report(
    workbook_path: Path,
    errors: list[dict[str, Any]],
    output_path: Path,
) -> None:
    """Create a highlighted workbook with row-level error code and description columns."""
    workbook = load_workbook(workbook_path)
    errors_by_sheet: dict[str, dict[int, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for error in errors:
        errors_by_sheet[error["sheet"]][int(error["row"])].append(error)

    for sheet_name, rows in errors_by_sheet.items():
        worksheet = workbook[sheet_name]
        error_code_column = _worksheet_column(worksheet, "Error Codes") or worksheet.max_column + 1
        description_column = _worksheet_column(worksheet, "Error Description") or error_code_column + 1
        suggestion_column = _worksheet_column(worksheet, "Suggestion") or description_column + 1
        similarity_column = _worksheet_column(worksheet, "Suggestion Similarity (%)") or suggestion_column + 1
        worksheet.cell(1, error_code_column, "Error Codes")
        worksheet.cell(1, description_column, "Error Description")
        worksheet.cell(1, suggestion_column, "Suggestion")
        worksheet.cell(1, similarity_column, "Suggestion Similarity (%)")
        for row_index, row_errors in rows.items():
            excel_row = row_index + 2
            worksheet.cell(excel_row, error_code_column, ";".join(get_error_code(error) for error in row_errors))
            worksheet.cell(
                excel_row,
                description_column,
                ";".join(format_error_description(error) for error in row_errors),
            )
            suggestions = [error.get("suggestion") for error in row_errors if error.get("suggestion")]
            scores = [error.get("suggestion_score") for error in row_errors if error.get("suggestion_score") is not None]
            worksheet.cell(excel_row, suggestion_column, ";".join(suggestions) or None)
            worksheet.cell(
                excel_row,
                similarity_column,
                ";".join(f"{score * 100:.2f}%" for score in scores) or None,
            )
            for error in row_errors:
                column = _worksheet_column(worksheet, str(error["column"]))
                if column is None:
                    continue
                fill = WARNING_FILL if error.get("severity") == "warning" else ERROR_FILL
                worksheet.cell(excel_row, column).fill = fill

    summary = workbook.create_sheet("Validation Summary")
    summary.append(["Metric", "Value"])
    summary.append(["Status", "PASS" if not errors else "FAIL"])
    summary.append(["Total Errors", sum(error.get("severity") == "error" for error in errors)])
    summary.append(["Total Warnings", sum(error.get("severity") == "warning" for error in errors)])
    summary.append([])
    summary.append(["Error Code", "Count"])
    for code, count in sorted(Counter(get_error_code(error) for error in errors).items()):
        summary.append([code, count])
    summary.append([])
    summary.append(["Sheet", "Count"])
    for sheet_name, count in sorted(Counter(error["sheet"] for error in errors).items()):
        summary.append([sheet_name, count])
    summary.append([])
    summary.append(["Suggestion", "Similarity (%)", "Sheet", "Row"])
    for error in errors:
        if error.get("suggestion"):
            summary.append(
                [
                    error["suggestion"],
                    f"{error.get('suggestion_score', 0) * 100:.2f}%",
                    error["sheet"],
                    int(error["row"]) + 2,
                ]
            )

    workbook.save(output_path)
