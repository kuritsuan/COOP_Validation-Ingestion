"""Placeholder validation functions for Excel data models."""

from typing import Any

import pandas as pd


ValidationResult = list[dict[str, Any]]


def validate_naming_convention(data: pd.DataFrame) -> ValidationResult:
    """Validate table and field names against the project naming conventions."""
    return []


def validate_domain(data: pd.DataFrame) -> ValidationResult:
    """Validate that domains and modules are approved for the data model."""
    return []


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