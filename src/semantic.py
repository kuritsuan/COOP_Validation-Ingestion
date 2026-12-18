"""Provider-neutral semantic glossary suggestion helpers."""

from dataclasses import dataclass
from math import sqrt
from typing import Iterable, Protocol

import pandas as pd


@dataclass(frozen=True)
class SemanticSuggestion:
    """An advisory glossary suggestion with similarity and review metadata."""

    business_term: str
    description: str
    glossary_domain: str
    score: float
    rationale: str
    requires_approval: bool = True


class SemanticProvider(Protocol):
    """Provider interface for text embeddings."""

    def embed(self, text: str) -> list[float]:
        """Return an embedding vector for text."""
        ...


class FakeSemanticProvider:
    """Deterministic offline provider for unit and integration tests."""

    def __init__(self, embeddings: dict[str, list[float]]) -> None:
        self.embeddings = embeddings

    def embed(self, text: str) -> list[float]:
        """Return a configured vector or an empty vector for unknown text."""
        return self.embeddings.get(text, [])


def cosine_similarity(left: list[float], right: list[float]) -> float:
    """Return cosine similarity for two vectors, or zero for invalid vectors."""
    if not left or not right or len(left) != len(right):
        return 0.0
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)


def _candidate_text(field_name: str, description: str) -> str:
    return f"Field: {field_name}\nDescription: {description}".strip()


def suggest_glossary_match(
    field_name: str,
    description: str,
    glossary: pd.DataFrame,
    provider: SemanticProvider,
    threshold: float = 0.85,
    min_margin: float = 0.05,
    glossary_domain: str | None = None,
    vector_cache: dict[str, list[float]] | None = None,
) -> SemanticSuggestion | None:
    """Return an advisory semantic match from the existing glossary.

    Candidates are filtered to the requested combined glossary domain when one
    is supplied. A result is suppressed when it is below threshold or too close
    to the runner-up to be considered unambiguous.
    A caller-provided cache reuses candidate embeddings across calls.
    """
    required_columns = {"Business Term", "Description", "Glossary Domain"}
    if not required_columns.issubset(glossary.columns) or not field_name.strip():
        return None

    candidates = glossary
    if glossary_domain is not None:
        candidates = candidates[candidates["Glossary Domain"] == glossary_domain]
    query_vector = provider.embed(_candidate_text(field_name, description))
    scored: list[tuple[float, int, pd.Series]] = []
    for index, row in candidates.iterrows():
        candidate_text = _candidate_text(str(row["Business Term"]), str(row["Description"]))
        if vector_cache is not None:
            if candidate_text not in vector_cache:
                vector_cache[candidate_text] = provider.embed(candidate_text)
            candidate_vector = vector_cache[candidate_text]
        else:
            candidate_vector = provider.embed(candidate_text)
        score = cosine_similarity(query_vector, candidate_vector)
        scored.append((score, int(index), row))
    if not scored:
        return None

    scored.sort(key=lambda item: (-item[0], str(item[2]["Business Term"]), item[1]))
    best_score, _, best_row = scored[0]
    second_score = scored[1][0] if len(scored) > 1 else 0.0
    if best_score < threshold or best_score - second_score < min_margin:
        return None
    return SemanticSuggestion(
        business_term=str(best_row["Business Term"]),
        description=str(best_row["Description"]),
        glossary_domain=str(best_row["Glossary Domain"]),
        score=best_score,
        rationale="Highest cosine similarity among eligible glossary entries",
    )
