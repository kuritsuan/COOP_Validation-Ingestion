"""Validation functions for Excel data models."""

import re
from typing import Any

import networkx as nx
import pandas as pd

from src.database_client import RegistryClient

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
    "Domain Name",
    "Glossary Domain",
    "L1 Domain",
    "L2 Domain",
    "L3 Domain",
)
DOMAIN_LEVELS = ("L1 Domain", "L2 Domain", "L3 Domain")
MODULE_COLUMNS = ("module", "Module")
DEPENDENCY_COLUMNS = (
    "Lineage",
)
# Cross-domain joins are allowed only for tier 4 tables; same-domain joins are unrestricted.
CROSS_DOMAIN_ALLOWED_TIERS = {4}
# A dependency must point to a lower-numbered tier. Tier 3 may depend on tier 3.
TIER_DEPENDENCY_RULES = {
    1: set(),
    2: {1},
    3: {1, 2, 3},
    4: {1, 2, 3},
}
CONSTRAINT_TABLE_COLUMNS = {
    "t_table_list": "Table List",
    "t_table_detail": "Table Detail",
}
CONSTRAINT_COLUMN_ALIASES = {
    "domainname": DOMAIN_COLUMNS,
    "modelname": ("Model Name",),
    "dataownerrole": ("Data Owner Role", "Table Owner"),
    "datastewardrole": ("Data Steward Role",),
}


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
                    continue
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
                            "error_code": "N01",
                            "message": f"{result_column} must use lowercase snake_case",
                        }
                    )

    return errors


def validate_domain(data: pd.DataFrame) -> ValidationResult:
    """Validate that domains and modules are approved for the data model."""
    errors: ValidationResult = []

    columns_to_validate = [(column, column, APPROVED_DOMAINS) for column in DOMAIN_LEVELS]
    columns_to_validate.extend(
        (column, "domain", APPROVED_DOMAINS)
        for column in DOMAIN_COLUMNS
        if column not in DOMAIN_LEVELS
    )
    columns_to_validate.extend(
        (column, "module", APPROVED_MODULES) for column in MODULE_COLUMNS
    )
    for column, result_column, approved_values in columns_to_validate:
        if column not in data.columns:
            continue
        for row_index, value in data[column].items():
            if _is_empty(value):
                continue
            if value not in approved_values:
                errors.append(
                    {
                        "row": row_index,
                        "column": result_column,
                        "value": value,
                        "severity": "error",
                        "error_code": "D01",
                        "message": f"{value} is not an approved {result_column}",
                    }
                )

    return errors


def validate_dependencies(data: pd.DataFrame) -> ValidationResult:
    """Validate tier direction and cycles in the table dependency graph."""
    errors: ValidationResult = []
    table_column = next((column for column in ("Table Name", "table_name") if column in data.columns), None)
    tier_column = next((column for column in ("Tier", "tier") if column in data.columns), None)
    if table_column is None:
        return errors

    table_rows = {
        value: row_index
        for row_index, value in data[table_column].items()
        if not _is_empty(value)
    }
    table_tiers = {
        value: data.at[row_index, tier_column]
        for value, row_index in table_rows.items()
        if tier_column is not None and not _is_empty(data.at[row_index, tier_column])
    }
    graph = nx.DiGraph()
    graph.add_nodes_from(table_rows)
    edges: list[tuple[str, str, int, str, str]] = []

    for column in DEPENDENCY_COLUMNS:
        if column not in data.columns:
            continue
        for row_index, raw_value in data[column].items():
            if _is_empty(raw_value):
                continue
            table_name = data.at[row_index, table_column]
            if _is_empty(table_name):
                continue
            references = [
                dependency.strip()
                for dependency in str(raw_value).split(";")
                if dependency.strip() in table_rows and dependency.strip() != table_name
            ]
            for dependency in references:
                graph.add_edge(table_name, dependency)
                edges.append((table_name, dependency, row_index, column, raw_value))

    # Pass 1: every dependency must be in an allowed lower tier.
    for table_name, dependency, row_index, column, raw_value in edges:
        table_tier = table_tiers.get(table_name)
        dependency_tier = table_tiers.get(dependency)
        allowed_tiers = TIER_DEPENDENCY_RULES.get(table_tier)
        if allowed_tiers is None or dependency_tier is None or dependency_tier in allowed_tiers:
            continue
        errors.append(
            {
                "row": row_index,
                "column": column,
                "value": raw_value,
                "severity": "error",
                "error_code": "DEP01",
                "message": (
                    f"{table_name} (tier {table_tier}) cannot depend on "
                    f"{dependency} (tier {dependency_tier})"
                ),
            }
        )

    # Pass 2: tag every table participating in any directed cycle.
    cycle_tables = {table for cycle in nx.simple_cycles(graph) for table in cycle}
    for table_name in cycle_tables:
        row_index = table_rows[table_name]
        errors.append(
            {
                "row": row_index,
                "column": table_column,
                "value": table_name,
                "severity": "error",
                "error_code": "DEP01",
                "message": f"{table_name} participates in a circular dependency",
            }
        )

    return errors


def validate_cross_domain_joins(data: pd.DataFrame) -> ValidationResult:
    """Validate tier restrictions for cross-domain Lineage references."""
    errors: ValidationResult = []
    table_column = next(
        (column for column in ("Table Name", "table_name") if column in data.columns),
        None,
    )
    tier_column = next(
        (column for column in ("Tier", "tier") if column in data.columns),
        None,
    )
    lineage_column = "Lineage" if "Lineage" in data.columns else None
    domain_columns = [column for column in DOMAIN_LEVELS if column in data.columns]
    if not table_column or not tier_column or not domain_columns or not lineage_column:
        return errors

    table_rows = {
        value: row_index
        for row_index, value in data[table_column].items()
        if not _is_empty(value)
    }
    table_domains = {
        value: tuple(data.at[row_index, column] for column in domain_columns)
        for value, row_index in table_rows.items()
        if all(not _is_empty(data.at[row_index, column]) for column in domain_columns)
    }

    for row_index, raw_lineage in data[lineage_column].items():
        if _is_empty(raw_lineage):
            continue
        table_name = data.at[row_index, table_column]
        if _is_empty(table_name):
            continue
        table_tier = data.at[row_index, tier_column]
        table_domain = table_domains.get(table_name)
        if table_domain is None:
            continue
        for dependency in str(raw_lineage).split(";"):
            dependency = dependency.strip()
            if dependency not in table_rows or dependency == table_name:
                continue
            dependency_domain = table_domains.get(dependency)
            if dependency_domain is None or dependency_domain == table_domain:
                continue
            if table_tier in CROSS_DOMAIN_ALLOWED_TIERS:
                continue
            errors.append(
                {
                    "row": row_index,
                    "column": lineage_column,
                    "value": raw_lineage,
                    "severity": "error",
                    "error_code": "X01",
                    "message": (
                        f"{table_name} (tier {table_tier}) cannot join across domains "
                        f"with {dependency}"
                    ),
                }
            )

    return errors


def validate_existence(data: pd.DataFrame, registry: RegistryClient) -> ValidationResult:
    """Validate Lineage references against the current file and registry."""
    errors: ValidationResult = []
    table_column = next(
        (column for column in ("Table Name", "table_name") if column in data.columns),
        None,
    )
    lineage_column = "Lineage" if "Lineage" in data.columns else None
    if table_column is None or lineage_column is None:
        return errors

    defined_tables = {
        table_name for table_name in data[table_column] if not _is_empty(table_name)
    }
    for row_index, raw_lineage in data[lineage_column].items():
        if _is_empty(raw_lineage):
            continue
        for dependency in str(raw_lineage).split(";"):
            dependency = dependency.strip()
            if not dependency or dependency in defined_tables or registry.table_exists(dependency):
                continue
            errors.append(
                {
                    "row": row_index,
                    "column": lineage_column,
                    "value": dependency,
                    "severity": "error",
                    "error_code": "EX01",
                    "message": (
                        f"Lineage reference {dependency} does not exist in the current file "
                        "or the metadata registry"
                    ),
                }
            )

    return errors


def _normalized_column_name(value: str) -> str:
    """Normalize worksheet headers for constraint-to-data matching."""
    return re.sub(r"[^a-z0-9]", "", value.lower())


def _is_empty(value: Any) -> bool:
    """Return whether a worksheet value is missing or blank."""
    return pd.isna(value) or (isinstance(value, str) and not value.strip())


def validate_completeness(
    data: pd.DataFrame,
    constraints: pd.DataFrame,
) -> ValidationResult:
    """Validate required fields described by the constraints worksheet."""
    errors: ValidationResult = []
    required_column = next(
        (column for column in constraints.columns if _normalized_column_name(column) == "required"),
        None,
    )
    constraint_column = next(
        (column for column in constraints.columns if _normalized_column_name(column) == "column"),
        None,
    )
    table_column = next(
        (column for column in constraints.columns if _normalized_column_name(column) == "table"),
        None,
    )
    if not required_column or not constraint_column:
        return errors

    normalized_data_columns = {_normalized_column_name(column) for column in data.columns}
    target_table = (
        "t_table_detail"
        if "fieldname" in normalized_data_columns
        else "t_table_list"
    )
    if table_column:
        constraints = constraints[
            constraints[table_column]
            .fillna("")
            .map(_normalized_column_name)
            .eq(_normalized_column_name(target_table))
        ]
    if constraints.empty:
        return errors

    required_rows = constraints[
        constraints[required_column].fillna(False).astype(bool)
        & constraints[constraint_column].notna()
        & constraints[constraint_column].astype(str).str.strip().ne("")
    ]
    data_columns = {_normalized_column_name(column): column for column in data.columns}
    for _, constraint in required_rows.iterrows():
        constraint_name = str(constraint[constraint_column]).strip()
        aliases = CONSTRAINT_COLUMN_ALIASES.get(
            _normalized_column_name(constraint_name),
            (constraint_name,),
        )
        data_column = next(
            (data_columns[_normalized_column_name(alias)] for alias in aliases if _normalized_column_name(alias) in data_columns),
            None,
        )
        if data_column is None:
            continue
        for row_index, value in data[data_column].items():
            if _is_empty(value):
                errors.append(
                    {
                        "row": row_index,
                        "column": data_column,
                        "value": None,
                        "severity": "error",
                        "error_code": "C01",
                        "message": f"{data_column} is required",
                    }
                )

    return errors


def validate_glossary_uniqueness(data: pd.DataFrame) -> ValidationResult:
    """Validate that each business term appears once within a glossary domain."""
    term_column = next(
        (
            column
            for column in ("Business Term", "Glossary Term", "Term", "business_term", "glossary_term")
            if column in data.columns
        ),
        None,
    )
    domain_column = next(
        (column for column in ("Glossary Domain", "glossary_domain", "Domain") if column in data.columns),
        None,
    )
    if term_column is None or domain_column is None:
        return []

    errors: ValidationResult = []
    grouped = data.groupby([domain_column, term_column], dropna=False, sort=False)
    for (domain, term), rows in grouped:
        if _is_empty(domain) or _is_empty(term) or len(rows) <= 1:
            continue
        for row_index in rows.index:
            errors.append(
                {
                    "row": row_index,
                    "column": term_column,
                    "value": term,
                    "severity": "error",
                    "error_code": "G01",
                    "message": f"Glossary term {term} appears more than once in domain {domain}",
                }
            )
    return errors


def _same_value(left: Any, right: Any) -> bool:
    """Compare worksheet values while treating missing values consistently."""
    if _is_empty(left) and _is_empty(right):
        return True
    return left == right


def _consistency_error(
    row_index: int,
    column: str,
    actual: Any,
    field_name: str,
    domain: str,
    expected: Any,
) -> dict[str, Any]:
    return {
        "row": row_index,
        "column": column,
        "value": actual,
        "severity": "error",
        "error_code": "DD01",
        "message": (
            f"Field {field_name} has inconsistent {column} in domain {domain}. "
            f"Expected: {expected}, Found: {actual}"
        ),
    }


def validate_data_dictionary_consistency(
    table_detail: pd.DataFrame,
    glossary: pd.DataFrame,
    registry: RegistryClient,
) -> ValidationResult:
    """Compare Table Detail terms and descriptions with glossary and registry truth."""
    field_column = "Field Name"
    glossary_domain_column = "Glossary Domain"
    domain_columns = DOMAIN_LEVELS
    if field_column not in table_detail.columns or field_column not in glossary.columns:
        return []
    if glossary_domain_column not in glossary.columns or not all(
        column in table_detail.columns for column in domain_columns
    ):
        return []

    comparable_columns = [
        column
        for column in ("Business Term", "Description")
        if column in glossary.columns and column in table_detail.columns
    ]
    glossary_lookup = {
        (row[field_column], row[glossary_domain_column]): row
        for _, row in glossary.iterrows()
        if not _is_empty(row[field_column]) and not _is_empty(row[glossary_domain_column])
    }

    errors: ValidationResult = []
    for row_index, row in table_detail.iterrows():
        field_name = row[field_column]
        if _is_empty(field_name):
            continue
        domain = "_".join(str(row[column]) for column in domain_columns)
        expected_values = glossary_lookup.get((field_name, domain))
        registry_values = registry.get_glossary(field_name, domain)
        for column in comparable_columns:
            actual = row[column]
            if expected_values is not None and not _same_value(actual, expected_values[column]):
                errors.append(_consistency_error(row_index, column, actual, field_name, domain, expected_values[column]))
            if registry_values is not None:
                registry_key = "business_term" if column == "Business Term" else "description"
                expected = registry_values[registry_key]
                if not _same_value(actual, expected):
                    errors.append(_consistency_error(row_index, column, actual, field_name, domain, expected))
    return errors