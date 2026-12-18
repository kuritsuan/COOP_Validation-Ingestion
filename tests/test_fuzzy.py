"""Unit tests for manual fuzzy matching."""

import pytest

import src.fuzzy as fuzzy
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


def _unfiltered_best_match(candidate, known_names, threshold):
    if not candidate.strip():
        return None
    matches = [
        fuzzy.Match(value=name, score=similarity(candidate, name))
        for name in set(known_names)
        if name.strip()
    ]
    if not matches:
        return None
    best = min(matches, key=lambda match: (-match.score, match.value))
    return best if best.score >= threshold else None


@pytest.mark.parametrize("candidate,names", [
    ("", {"table", ""}),
    ("   ", {"table"}),
    (" SALES_table ", {"sales_table", "sales_tabel", "x"}),
    ("cat", {"cab", "car", "c", "catalog", "  "}),
    ("x", {"x", "y", "long_table_name"}),
    ("Straße", {"STRASSE", "stras", "s"}),
    ("table", set()),
])
@pytest.mark.parametrize("threshold", [0.0, 0.5, 0.8, 0.99, 1.0, 1.1])
def test_best_match_length_filter_matches_unfiltered_reference(candidate, names, threshold):
    assert best_match(candidate, names, threshold) == _unfiltered_best_match(
        candidate, names, threshold
    )


def test_best_match_length_filter_skips_impossible_candidates(monkeypatch):
    calls = []
    original = fuzzy.similarity

    def counting_similarity(left, right):
        calls.append(right)
        return original(left, right)

    monkeypatch.setattr(fuzzy, "similarity", counting_similarity)
    names = {"sales_table", "sales_tabel", "x", "a_very_long_table_name"}
    assert best_match("sales_table", names, 0.8).value == "sales_table"
    assert set(calls) == {"sales_table", "sales_tabel"}
