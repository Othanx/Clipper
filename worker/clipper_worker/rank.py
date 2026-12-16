"""Explainable, deterministic candidate ranking.

Scores are normalized feature inputs from later extractors. Missing features are
neutral (0.5), so the engine never invents evidence. Historical preference is an
optional per-user signal and remains capped at its explicit 10% weight.
"""
from __future__ import annotations

from typing import Any

WEIGHTS = {
    "hook_strength": 0.20,
    "context_completeness": 0.20,
    "semantic_interest": 0.15,
    "audio_dynamics": 0.10,
    "visual_activity": 0.10,
    "payoff_value": 0.15,
    "preference_match": 0.10,
}


def score_candidate(features: dict[str, Any]) -> dict[str, Any]:
    """Return a 0–100 score and per-feature contribution breakdown.

    Each supplied feature must be numeric in [0, 1]. Missing values use 0.5.
    """
    unknown = set(features) - set(WEIGHTS)
    if unknown:
        raise ValueError(f"Unknown ranking feature(s): {', '.join(sorted(unknown))}")
    normalized: dict[str, float] = {}
    for name in WEIGHTS:
        value = features.get(name, 0.5)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"Feature '{name}' must be a number between 0 and 1.")
        if not 0 <= float(value) <= 1:
            raise ValueError(f"Feature '{name}' must be between 0 and 1.")
        normalized[name] = float(value)
    contributions = {name: round(value * WEIGHTS[name] * 100, 2) for name, value in normalized.items()}
    score = round(sum(contributions.values()), 2)
    return {
        "score": score,
        "features": normalized,
        "contributions": contributions,
        "model": "clipper-transparent-baseline-v0.1",
        "confidence": "low" if not features else "provisional",
        "note": "Editorial estimate only; not a prediction or guarantee of social-media performance.",
    }


def rank_candidates(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Score candidates and sort by score, then start time for stable output."""
    ranked = []
    for candidate in candidates:
        result = dict(candidate)
        result["ranking"] = score_candidate(candidate.get("features", {}))
        ranked.append(result)
    return sorted(ranked, key=lambda item: (-item["ranking"]["score"], item.get("start", 0)))
