"""Unit tests for manual fuzzy matching."""

import pytest

from src.fuzzy import best_match, levenshtein_distance, similarity


def test_levenshtein_distance_handles_insertions_deletions_and_substitutions():
    assert levenshtein_distance("table", "tables") == 1
    assert levenshtein_distance("tables", "table") == 1
    assert levenshtein_distance("table", "cable") == 1


def test_similarity_normalizes_case_and_whitespace():
    assert similarity(" Sales_Table ", "sales_table") == 1.0


def test_similarity_handles_empty_strings():
    assert similarity("", "") == 1.0
    assert similarity("table", "") == 0.0


def test_best_match_returns_deterministic_highest_match():
    result = best_match("sales_tabel", {"sales_table", "sales_cable"}, threshold=0.8)

    assert result is not None
    assert result.value == "sales_table"
    assert result.score >= 0.8


def test_best_match_resolves_ties_lexically():
    result = best_match("cat", {"cab", "car"}, threshold=0.5)

    assert result is not None
    assert result.value == "cab"


@pytest.mark.parametrize("threshold, expected", [(0.8, True), (1.0, False)])
def test_best_match_respects_threshold_boundary(threshold, expected):
    result = best_match("sales_tabel", ["sales_table"], threshold=threshold)

    assert (result is not None) is expected


def test_best_match_ignores_empty_candidate_and_names():
    assert best_match("", ["sales_table"]) is None
    assert best_match("sales_table", []) is None
