"""Optional pyannote.audio speaker diarization adapter.

Requires an account-approved Hugging Face access token and acceptance of the
model terms. This module never stores or prints the token.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any


def diarize_video(
    source: Path,
    segments: list[dict[str, Any]],
    token: str | None = None,
    model_name: str = "pyannote/speaker-diarization-3.1",
) -> dict[str, Any]:
    if not source.exists() or not source.is_file():
        raise FileNotFoundError(f"Video file not found: {source}")
    access_token = token or os.environ.get("HF_TOKEN")
    if not access_token:
        raise RuntimeError("Speaker diarization requires HF_TOKEN and access to the selected pyannote model.")
    try:
        from pyannote.audio import Pipeline
    except ImportError as exc:
        raise RuntimeError("Install optional speaker dependencies: pip install -r worker/requirements-speakers.txt") from exc

    with tempfile.TemporaryDirectory(prefix="clipper-speakers-") as temp_dir:
        audio_path = Path(temp_dir) / "mono.wav"
        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source),
             "-vn", "-ac", "1", "-ar", "16000", str(audio_path)],
            capture_output=True, text=True, check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "Could not extract audio for speaker diarization.")

        pipeline = Pipeline.from_pretrained(model_name, use_auth_token=access_token)
        annotation = pipeline(str(audio_path))
        turns = []
        for turn, _, speaker in annotation.itertracks(yield_label=True):
            turns.append({
                "start": round(float(turn.start), 3),
                "end": round(float(turn.end), 3),
                "speaker": str(speaker),
            })

    labeled = []
    for segment in segments:
        start, end = float(segment["start"]), float(segment["end"])
        overlap_by_speaker: dict[str, float] = {}
        for turn in turns:
            overlap = max(0.0, min(end, turn["end"]) - max(start, turn["start"]))
            if overlap:
                overlap_by_speaker[turn["speaker"]] = overlap_by_speaker.get(turn["speaker"], 0.0) + overlap
        item = dict(segment)
        item["speaker_id"] = max(overlap_by_speaker, key=overlap_by_speaker.get) if overlap_by_speaker else None
        labeled.append(item)

    return {
        "model": model_name,
        "segments": labeled,
        "speaker_count": len({turn["speaker"] for turn in turns}),
        "speaker_turns": turns,
        "limitations": [
            "Diarization labels are estimates and may confuse overlapping voices or similar-sounding speakers.",
            "The selected model may require accepting its terms on Hugging Face.",
            "The access token must be supplied through a private environment variable and never committed.",
        ],
    }
