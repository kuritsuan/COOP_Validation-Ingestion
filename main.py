"""Run all placeholder validators against the Excel model template."""

from pathlib import Path

import pandas as pd

from src.database_client import FakeDatabaseClient, RegistryClient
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


def main() -> None:
    """Load the template, run every validator for every sheet, and print results."""
    workbook_path = Path(__file__).with_name("template.xlsx")
    workbook = pd.ExcelFile(workbook_path)
    registry = RegistryClient(Path(__file__).with_name("metadata_registry.json"))
    validation_results: list[dict[str, object]] = []

    for sheet_name in workbook.sheet_names:
        data = pd.read_excel(workbook, sheet_name=sheet_name)
        print(f"{sheet_name}:")
        database_client = FakeDatabaseClient(
            set(data.get("Table Name", pd.Series(dtype=str)).dropna()),
            {},
        )
        for validator in VALIDATORS:
            if validator.__name__ == "validate_completeness":
                result = validator(data, pd.read_excel(workbook, sheet_name="constraints"))
            elif validator.__name__ == "validate_existence":
                result = validator(data, database_client, registry)
            else:
                result = validator(data)
            validation_results.extend(result)
            print(f"  {validator.__name__}: {result}")

    if not any(result["severity"] == "error" for result in validation_results):
        detail = pd.read_excel(workbook, sheet_name="Table Detail")
        for table_name, rows in detail.groupby("Table Name", dropna=True):
            columns = set(rows["Field Name"].dropna().astype(str))
            registry.register(table_name, columns)
        registry.save()


if __name__ == "__main__":
    main()