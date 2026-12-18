"""Dependency-free fuzzy matching helpers for table-name suggestions."""

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Match:
    """A candidate match and its normalized similarity score."""

    value: str
    score: float


def _normalize(value: str) -> str:
    """Normalize case and surrounding whitespace before comparison."""
    return value.strip().casefold()


def levenshtein_distance(left: str, right: str) -> int:
    """Return the minimum single-character edit distance between two strings."""
    left = _normalize(left)
    right = _normalize(right)
    if len(left) < len(right):
        left, right = right, left
    if not right:
        return len(left)

    previous = list(range(len(right) + 1))
    for left_index, left_char in enumerate(left, start=1):
        current = [left_index]
        for right_index, right_char in enumerate(right, start=1):
            insertion = current[right_index - 1] + 1
            deletion = previous[right_index] + 1
            substitution = previous[right_index - 1] + (left_char != right_char)
            current.append(min(insertion, deletion, substitution))
        previous = current
    return previous[-1]


def similarity(left: str, right: str) -> float:
    """Return normalized Levenshtein similarity in the range 0.0 to 1.0."""
    normalized_left = _normalize(left)
    normalized_right = _normalize(right)
    longest = max(len(normalized_left), len(normalized_right))
    if longest == 0:
        return 1.0
    return 1.0 - levenshtein_distance(normalized_left, normalized_right) / longest


def best_match(
    candidate: str,
    known_names: Iterable[str],
    threshold: float = 0.8,
) -> Match | None:
    """Return the highest-scoring known name at or above ``threshold``.

    Ties are resolved lexically by the original candidate value so results are
    deterministic regardless of set iteration order.

    Edit distance is at least the difference in normalized string lengths, so
    similarity cannot exceed 1 - abs(len(left) - len(right)) / max(len(left),
    len(right)). Candidates below the threshold by this bound are skipped.
    """
    if not candidate.strip():
        return None
    candidate_length = len(_normalize(candidate))
    matches = [
        Match(value=name, score=similarity(candidate, name))
        for name in set(known_names)
        if name.strip()
        and 1.0 - abs(candidate_length - len(_normalize(name)))
        / max(candidate_length, len(_normalize(name))) >= threshold
    ]
    if not matches:
        return None
    
    best = min(matches, key=lambda match: (-match.score, match.value))
    return best if best.score >= threshold else None
