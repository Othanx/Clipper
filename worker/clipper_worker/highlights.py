"""Transcript-driven rough highlight proposals and heuristic feature extraction.

This is a transparent baseline, not a learned semantic model. It uses transcript
text and timestamps only; visual/audio dynamics and per-user preferences remain
neutral until dedicated extractors and consented feedback data exist.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from .rank import rank_candidates

HOOK_CUES = ("here's why", "the reason", "the secret", "what if", "how to", "you need to", "i learned", "the biggest", "the mistake")
INTEREST_CUES = ("because", "but", "however", "actually", "imagine", "important", "never", "always", "secret", "mistake", "discover", "why")
PAYOFF_CUES = ("so", "therefore", "that means", "the result", "in conclusion", "the lesson", "which is why", "that's how")


def _contains_phrase(text: str, phrases: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(phrase in lowered for phrase in phrases)


def transcript_features(text: str, duration: float) -> dict[str, float]:
    """Derive bounded, explainable 0–1 signals from one transcript window."""
    cleaned = text.strip()
    words = re.findall(r"\b[\w']+\b", cleaned)
    count = len(words)
    lower = cleaned.lower()
    hook = 0.35 + (0.45 if _contains_phrase(lower, HOOK_CUES) else 0.0)
    if cleaned.endswith("?"):
        hook += 0.15
    completeness = min(1.0, count / 55.0) * 0.75 + (0.25 if re.search(r"[.!?][\"']?$", cleaned) else 0.0)
    interest = min(1.0, sum(1 for cue in INTEREST_CUES if cue in lower) / 3.0 + (0.2 if re.search(r"\b\d+(?:\.\d+)?%?\b", lower) else 0.0))
    payoff = 0.35 + (0.55 if _contains_phrase(lower, PAYOFF_CUES) else 0.0)
    # Duration outside the usual short-form range is a mild completeness penalty.
    if duration < 12 or duration > 60:
        completeness *= 0.8
    return {
        "hook_strength": round(min(1.0, hook), 3),
        "context_completeness": round(min(1.0, completeness), 3),
        "semantic_interest": round(min(1.0, interest), 3),
        "audio_dynamics": 0.5,
        "visual_activity": 0.5,
        "payoff_value": round(min(1.0, payoff), 3),
        "preference_match": 0.5,
    }


def propose_highlights(segments: list[dict[str, Any]], min_seconds: float = 15.0, max_seconds: float = 60.0) -> list[dict[str, Any]]:
    """Group timestamped ASR segments into candidate windows and rank them."""
    valid = [s for s in segments if isinstance(s.get("start"), (int, float)) and isinstance(s.get("end"), (int, float)) and s["end"] > s["start"] and str(s.get("text", "")).strip()]
    valid.sort(key=lambda s: (s["start"], s["end"]))
    groups: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    group_start = 0.0
    for segment in valid:
        if not current:
            current = [segment]
            group_start = float(segment["start"])
            continue
        if float(segment["end"]) - group_start > max_seconds:
            if float(current[-1]["end"]) - group_start >= min_seconds:
                groups.append(current)
            current = [segment]
            group_start = float(segment["start"])
        else:
            current.append(segment)
    if current and float(current[-1]["end"]) - group_start >= min_seconds:
        groups.append(current)

    candidates = []
    for group in groups:
        start, end = float(group[0]["start"]), float(group[-1]["end"])
        text = " ".join(str(item["text"]).strip() for item in group)
        duration = end - start
        candidates.append({
            "start": round(start, 3),
            "end": round(end, 3),
            "duration": round(duration, 3),
            "text": text,
            "stage": "transcript_candidate",
            "features": transcript_features(text, duration),
        })
    return rank_candidates(candidates)


def main() -> int:
    parser = argparse.ArgumentParser(description="Propose transcript-driven highlight windows.")
    parser.add_argument("transcript", type=Path, help="JSON output produced by clipper_worker.transcribe")
    parser.add_argument("--output", type=Path, help="JSON output path (defaults to stdout)")
    args = parser.parse_args()
    try:
        payload = json.loads(args.transcript.read_text(encoding="utf-8"))
        segments = payload.get("segments")
        if not isinstance(segments, list):
            raise ValueError("Transcript JSON must contain a 'segments' array.")
        result = {
            "engine": "clipper-transcript-heuristics-v0.1",
            "candidate_count": 0,
            "candidates": propose_highlights(segments),
            "limitations": [
                "Ranking uses transparent text heuristics, not a trained language model.",
                "Audio dynamics, visual activity and historical user preferences are neutral placeholders.",
                "Human review is required before publishing.",
            ],
        }
        result["candidate_count"] = len(result["candidates"])
        rendered = json.dumps(result, indent=2, ensure_ascii=False)
        if args.output:
            args.output.write_text(rendered + "\\n", encoding="utf-8")
            print(f"Highlight proposals written to {args.output}")
        else:
            print(rendered)
        return 0
    except Exception as exc:
        print(f"Highlight proposal failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
