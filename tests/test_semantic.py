"""Offline tests for semantic glossary suggestions."""

import pandas as pd

from src.semantic import FakeSemanticProvider, cosine_similarity, suggest_glossary_match


def test_cosine_similarity_handles_matching_and_invalid_vectors():
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == 1.0
    assert cosine_similarity([], [1.0]) == 0.0
    assert cosine_similarity([1.0], [1.0, 0.0]) == 0.0


def test_suggest_glossary_match_returns_highest_same_domain_candidate():
    glossary = pd.DataFrame(
        {
            "Business Term": ["Customer Identifier", "Trade Identifier"],
            "Description": ["Identifier for a customer", "Identifier for a trade"],
            "Glossary Domain": ["sales_domain", "sales_domain"],
        }
    )
    query = "Field: client_id\nDescription: Identifier for a customer"
    customer = "Field: Customer Identifier\nDescription: Identifier for a customer"
    trade = "Field: Trade Identifier\nDescription: Identifier for a trade"
    provider = FakeSemanticProvider({query: [1.0, 0.0], customer: [1.0, 0.0], trade: [0.0, 1.0]})

    result = suggest_glossary_match("client_id", "Identifier for a customer", glossary, provider, glossary_domain="sales_domain")

    assert result is not None
    assert result.business_term == "Customer Identifier"
    assert result.requires_approval is True
    assert result.score == 1.0


def test_suggest_glossary_match_filters_wrong_domain():
    glossary = pd.DataFrame(
        {
            "Business Term": ["Customer Identifier"],
            "Description": ["Identifier for a customer"],
            "Glossary Domain": ["risk_domain"],
        }
    )
    provider = FakeSemanticProvider({})

    assert suggest_glossary_match("client_id", "Identifier", glossary, provider, glossary_domain="sales_domain") is None


def test_suggest_glossary_match_suppresses_below_threshold():
    glossary = pd.DataFrame(
        {
            "Business Term": ["Customer Identifier"],
            "Description": ["Identifier"],
            "Glossary Domain": ["sales_domain"],
        }
    )
    query = "Field: client_id\nDescription: Different"
    candidate = "Field: Customer Identifier\nDescription: Identifier"
    provider = FakeSemanticProvider({query: [1.0, 0.0], candidate: [0.0, 1.0]})

    assert suggest_glossary_match("client_id", "Different", glossary, provider, threshold=0.9) is None


def test_suggest_glossary_match_suppresses_ambiguous_candidates():
    glossary = pd.DataFrame(
        {
            "Business Term": ["Customer Identifier", "Client Identifier"],
            "Description": ["Customer id", "Client id"],
            "Glossary Domain": ["sales_domain", "sales_domain"],
        }
    )
    query = "Field: id\nDescription: identifier"
    first = "Field: Customer Identifier\nDescription: Customer id"
    second = "Field: Client Identifier\nDescription: Client id"
    provider = FakeSemanticProvider({query: [1.0, 0.0], first: [1.0, 0.0], second: [0.99, 0.1]})

    assert suggest_glossary_match("id", "identifier", glossary, provider, min_margin=0.05) is None


def test_suggest_glossary_match_handles_empty_glossary():
    glossary = pd.DataFrame(columns=["Business Term", "Description", "Glossary Domain"])
    assert suggest_glossary_match("client_id", "Identifier", glossary, FakeSemanticProvider({})) is None


def test_semantic_candidate_cache_preserves_results_and_avoids_reembedding():
    glossary = pd.DataFrame({
        "Business Term": ["Customer Identifier", "Trade Identifier"],
        "Description": ["Customer id", "Trade id"],
        "Glossary Domain": ["sales", "sales"],
    })
    query = "Field: client_id\nDescription: identifier"
    customer = "Field: Customer Identifier\nDescription: Customer id"
    trade = "Field: Trade Identifier\nDescription: Trade id"

    class CountingProvider(FakeSemanticProvider):
        def __init__(self):
            super().__init__({query: [1.0, 0.0], customer: [1.0, 0.0], trade: [0.0, 1.0]})
            self.calls = []

        def embed(self, text):
            self.calls.append(text)
            return super().embed(text)

    provider = CountingProvider()
    uncached = suggest_glossary_match("client_id", "identifier", glossary, provider)
    provider.calls.clear()
    cache = {}
    first = suggest_glossary_match("client_id", "identifier", glossary, provider, vector_cache=cache)
    assert provider.calls == [query, customer, trade]
    provider.calls.clear()
    second = suggest_glossary_match("client_id", "identifier", glossary, provider, vector_cache=cache)

    assert uncached == first == second
    assert provider.calls == [query]
    assert set(cache) == {customer, trade}
