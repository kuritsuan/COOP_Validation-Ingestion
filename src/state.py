"""Load and validate validation policy state from JSON."""

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ValidationState:
    """Validated policy values for the deterministic validation engine."""

    approved_domains: frozenset[str]
    approved_modules: frozenset[str]
    tier_dependency_rules: dict[int, frozenset[int]]
    cross_domain_allowed_tiers: frozenset[int]
    fuzzy_match_threshold: float
    semantic_match_threshold: float = 0.85
    semantic_min_margin: float = 0.05


def _string_set(payload: Any, name: str) -> frozenset[str]:
    if not isinstance(payload, list) or not all(isinstance(value, str) for value in payload):
        raise ValueError(f"state.{name} must be a list of strings")
    return frozenset(payload)


def _tier_rules(payload: Any) -> dict[int, frozenset[int]]:
    if not isinstance(payload, dict):
        raise ValueError("state.tier_dependency_rules must be an object")
    rules: dict[int, frozenset[int]] = {}
    for tier, allowed in payload.items():
        try:
            tier_number = int(tier)
        except (TypeError, ValueError) as error:
            raise ValueError("tier_dependency_rules keys must be integer tiers") from error
        if not isinstance(allowed, list) or not all(isinstance(value, int) for value in allowed):
            raise ValueError(f"tier_dependency_rules[{tier}] must be a list of integers")
        rules[tier_number] = frozenset(allowed)
    return rules


def load_state(path: str | Path) -> ValidationState:
    """Load and validate the policy configuration at ``path``."""
    with Path(path).open(encoding="utf-8") as state_file:
        payload = json.load(state_file)
    if not isinstance(payload, dict):
        raise ValueError("state.json must contain a JSON object")

    required = {
        "approved_domains",
        "approved_modules",
        "tier_dependency_rules",
        "cross_domain_allowed_tiers",
        "fuzzy_match_threshold",
    }
    missing = required.difference(payload)
    if missing:
        raise ValueError(f"state.json is missing keys: {', '.join(sorted(missing))}")

    threshold = payload["fuzzy_match_threshold"]
    if not isinstance(threshold, (int, float)) or not 0.0 <= threshold <= 1.0:
        raise ValueError("fuzzy_match_threshold must be between 0.0 and 1.0")
    semantic_threshold = payload.get("semantic_match_threshold", 0.85)
    semantic_margin = payload.get("semantic_min_margin", 0.05)
    if not isinstance(semantic_threshold, (int, float)) or not 0.0 <= semantic_threshold <= 1.0:
        raise ValueError("semantic_match_threshold must be between 0.0 and 1.0")
    if not isinstance(semantic_margin, (int, float)) or not 0.0 <= semantic_margin <= 1.0:
        raise ValueError("semantic_min_margin must be between 0.0 and 1.0")
    allowed_tiers = payload["cross_domain_allowed_tiers"]
    if not isinstance(allowed_tiers, list) or not all(isinstance(value, int) for value in allowed_tiers):
        raise ValueError("cross_domain_allowed_tiers must be a list of integers")

    return ValidationState(
        approved_domains=_string_set(payload["approved_domains"], "approved_domains"),
        approved_modules=_string_set(payload["approved_modules"], "approved_modules"),
        tier_dependency_rules=_tier_rules(payload["tier_dependency_rules"]),
        cross_domain_allowed_tiers=frozenset(allowed_tiers),
        fuzzy_match_threshold=float(threshold),
        semantic_match_threshold=float(semantic_threshold),
        semantic_min_margin=float(semantic_margin),
    )
