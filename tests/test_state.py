"""Tests for validation policy state loading."""

import json

import pytest

from src.state import load_state


def test_load_state_normalizes_tiers_and_policy_values(tmp_path):
    path = tmp_path / "state.json"
    path.write_text(
        json.dumps(
            {
                "approved_domains": ["sales"],
                "approved_modules": ["sales_data"],
                "tier_dependency_rules": {"1": [], "3": [1, 2, 3]},
                "cross_domain_allowed_tiers": [4],
                "fuzzy_match_threshold": 0.8,
            }
        ),
        encoding="utf-8",
    )

    state = load_state(path)

    assert state.approved_domains == {"sales"}
    assert state.tier_dependency_rules == {1: frozenset(), 3: frozenset({1, 2, 3})}
    assert state.cross_domain_allowed_tiers == {4}
    assert state.fuzzy_match_threshold == 0.8


def test_load_state_rejects_missing_keys(tmp_path):
    path = tmp_path / "state.json"
    path.write_text("{}", encoding="utf-8")

    with pytest.raises(ValueError, match="missing keys"):
        load_state(path)


def test_load_state_rejects_invalid_threshold(tmp_path):
    path = tmp_path / "state.json"
    path.write_text(
        json.dumps(
            {
                "approved_domains": [],
                "approved_modules": [],
                "tier_dependency_rules": {},
                "cross_domain_allowed_tiers": [],
                "fuzzy_match_threshold": 2.0,
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="threshold"):
        load_state(path)
