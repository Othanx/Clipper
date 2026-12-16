"""Generate SRT and WebVTT captions from timestamped transcript JSON."""
from __future__ import annotations

import re
from typing import Any


def _timestamp(seconds: float, separator: str) -> str:
    milliseconds = max(0, round(float(seconds) * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d}{separator}{millis:03d}"


def _caption_units(segment: dict[str, Any]) -> list[dict[str, Any]]:
    words = segment.get("words") or []
    valid_words = [
        word for word in words
        if isinstance(word.get("start"), (int, float))
        and isinstance(word.get("end"), (int, float))
        and word["end"] > word["start"]
        and str(word.get("text", "")).strip()
    ]
    if valid_words:
        return valid_words
    text = str(segment.get("text", "")).strip()
    if not text or not isinstance(segment.get("start"), (int, float)) or not isinstance(segment.get("end"), (int, float)):
        return []
    return [{"start": segment["start"], "end": segment["end"], "text": text}]


def build_caption_cues(
    segments: list[dict[str, Any]],
    clip_start: float = 0.0,
    clip_end: float | None = None,
    max_words: int = 7,
    max_duration: float = 3.5,
) -> list[dict[str, Any]]:
    """Create readable short cues and shift timestamps to clip-relative time."""
    if max_words < 1 or max_duration <= 0:
        raise ValueError("max_words and max_duration must be positive.")
    units: list[dict[str, Any]] = []
    for segment in segments:
        for word in _caption_units(segment):
            start, end = float(word["start"]), float(word["end"])
            if end <= clip_start or (clip_end is not None and start >= clip_end):
                continue
            start = max(start, clip_start)
            end = min(end, clip_end) if clip_end is not None else end
            if end <= start:
                continue
            units.append({"start": start - clip_start, "end": end - clip_start, "text": str(word["text"]).strip()})
    units.sort(key=lambda item: (item["start"], item["end"]))

    cues: list[dict[str, Any]] = []
    current: list[dict[str, Any]] = []
    for unit in units:
        proposed = current + [unit]
        text = " ".join(item["text"] for item in proposed).strip()
        duration = proposed[-1]["end"] - proposed[0]["start"]
        sentence_end = bool(re.search(r"[.!?][\"']?$", unit["text"]))
        if current and (len(proposed) > max_words or duration > max_duration):
            cues.append(_make_cue(current))
            current = [unit]
        else:
            current = proposed
        if sentence_end and current:
            cues.append(_make_cue(current))
            current = []
    if current:
        cues.append(_make_cue(current))
    return cues


def _make_cue(units: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "start": round(units[0]["start"], 3),
        "end": round(units[-1]["end"], 3),
        "text": " ".join(item["text"] for item in units).strip(),
    }


def render_srt(cues: list[dict[str, Any]]) -> str:
    blocks = []
    for index, cue in enumerate(cues, start=1):
        blocks.append(
            f"{index}\n{_timestamp(cue['start'], ',')} --> {_timestamp(cue['end'], ',')}\n{cue['text']}"
        )
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def render_vtt(cues: list[dict[str, Any]]) -> str:
    blocks = ["WEBVTT"]
    for cue in cues:
        blocks.append(
            f"{_timestamp(cue['start'], '.')} --> {_timestamp(cue['end'], '.')}\n{cue['text']}"
        )
    return "\n\n".join(blocks) + "\n"
