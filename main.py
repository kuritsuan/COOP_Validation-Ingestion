"""Run all placeholder validators against the Excel model template."""

from pathlib import Path

import pandas as pd

from src.database_client import RegistryClient
from src.report import generate_report, run_all_validators
from src.state import load_state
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


VALIDATORS = [
    validate_naming_convention,
    validate_domain,
    validate_dependencies,
    validate_cross_domain_joins,
    validate_existence,
    validate_completeness,
    validate_glossary_uniqueness,
    validate_data_dictionary_consistency,
]


def ingest(
    data: pd.DataFrame,
    registry: RegistryClient,
    table_list: pd.DataFrame | None = None,
) -> None:
    """Register tables and fields after the complete validation succeeds."""
    datasets = [data] + ([table_list] if table_list is not None else [])
    for dataset in datasets:
        table_column = next(
            (column for column in ("Table Name", "table_name") if column in dataset.columns),
            None,
        )
        field_column = next(
            (column for column in ("Field Name", "field_name") if column in dataset.columns),
            None,
        )
        if table_column is None:
            continue

        for table_name, rows in dataset.groupby(table_column, dropna=True):
            columns = (
                set(rows[field_column].dropna().astype(str))
                if field_column is not None
                else set()
            )
            registry.register(str(table_name), columns)
    registry.save()


def ingest_glossary(glossary: pd.DataFrame, registry: RegistryClient) -> None:
    """Register glossary terms and descriptions after validation succeeds."""
    required_columns = {"Field Name", "Glossary Domain"}
    if not required_columns.issubset(glossary.columns):
        return
    for _, row in glossary.iterrows():
        if pd.isna(row["Field Name"]) or pd.isna(row["Glossary Domain"]):
            continue
        registry.register_glossary(
            str(row["Field Name"]),
            str(row["Glossary Domain"]),
            str(row.get("Business Term", "")),
            str(row.get("Description", "")),
        )
    registry.save()


def main() -> None:
    """Run validation, write a report, and ingest only when no errors exist."""
    workbook_path = Path(__file__).with_name("mixed.xlsx")
    output_path = Path(__file__).with_name("validation_report.xlsx")
    state = load_state(Path(__file__).with_name("state.json"))
    registry_path = Path(__file__).with_name("metadata_registry.json")
    errors = run_all_validators(workbook_path, state, registry_path)
    for error in errors:
        print(error)

    generate_report(workbook_path, errors, output_path)
    if errors:
        return

    workbook = pd.ExcelFile(workbook_path)
    registry = RegistryClient(registry_path)
    detail = pd.read_excel(workbook, sheet_name="Table Detail")
    table_list = pd.read_excel(workbook, sheet_name="Table List")
    ingest(detail, registry, table_list)
    ingest_glossary(pd.read_excel(workbook, sheet_name="Glossary"), registry)


if __name__ == "__main__":
    main()