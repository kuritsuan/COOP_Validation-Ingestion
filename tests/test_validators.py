"""Basic tests for the validation function interfaces."""

import pandas as pd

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


MOCK_DATA = pd.DataFrame(
    {
        "table_name": ["orders", "customers", "products"],
        "domain": ["sales", "sales", "catalog"],
        "field_name": ["order_id", "customer_id", "product_id"],
    }
)


def test_validate_naming_convention_returns_list():
    assert isinstance(validate_naming_convention(MOCK_DATA), list)


def test_validate_domain_returns_list():
    assert isinstance(validate_domain(MOCK_DATA), list)


def test_validate_dependencies_returns_list():
    assert isinstance(validate_dependencies(MOCK_DATA), list)


def test_validate_cross_domain_joins_returns_list():
    assert isinstance(validate_cross_domain_joins(MOCK_DATA), list)


def test_validate_existence_returns_list():
    assert isinstance(validate_existence(MOCK_DATA), list)


def test_validate_completeness_returns_list():
    assert isinstance(validate_completeness(MOCK_DATA), list)


def test_validate_glossary_uniqueness_returns_list():
    assert isinstance(validate_glossary_uniqueness(MOCK_DATA), list)


def test_validate_data_dictionary_consistency_returns_list():
    assert isinstance(validate_data_dictionary_consistency(MOCK_DATA), list)