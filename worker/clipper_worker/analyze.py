"""Deterministic first-pass video analysis using FFmpeg and PySceneDetect.

This stage extracts metadata, scene boundaries, silence intervals and candidate
ranges. It does not claim to understand semantic meaning; transcript-aware
ranking is a later pipeline stage.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from scenedetect import ContentDetector, SceneManager, open_video


def run(command: list[str]) -> str:
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"Command failed: {command[0]}")
    return result.stdout


def probe_video(path: Path) -> dict[str, Any]:
    raw = run([
        "ffprobe", "-v", "error", "-show_format", "-show_streams",
        "-of", "json", str(path),
    ])
    data = json.loads(raw)
    video_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    if not video_stream:
        raise ValueError("The supplied file has no video stream.")
    duration = float(data.get("format", {}).get("duration") or video_stream.get("duration") or 0)
    if duration <= 0:
        raise ValueError("Could not determine video duration.")
    return {
        "duration_seconds": round(duration, 3),
        "width": int(video_stream.get("width") or 0),
        "height": int(video_stream.get("height") or 0),
        "frame_rate": video_stream.get("avg_frame_rate"),
        "video_codec": video_stream.get("codec_name"),
        "audio_streams": sum(1 for s in data.get("streams", []) if s.get("codec_type") == "audio"),
        "format": data.get("format", {}).get("format_name"),
    }


def detect_silences(path: Path, noise_db: int = -32, min_silence: float = 0.45) -> list[dict[str, float]]:
    log = run([
        "ffmpeg", "-hide_banner", "-i", str(path), "-vn",
        "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}",
        "-f", "null", "-",
    ]) if False else ""
    # FFmpeg writes filter diagnostics to stderr and exits successfully for this null output.
    result = subprocess.run([
        "ffmpeg", "-hide_banner", "-i", str(path), "-vn",
        "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}",
        "-f", "null", "-",
    ], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "FFmpeg silence detection failed.")
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", result.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", result.stderr)]
    silences: list[dict[str, float]] = []
    for index, start in enumerate(starts):
        end = ends[index] if index < len(ends) else start
        if end >= start:
            silences.append({"start": round(start, 3), "end": round(end, 3), "duration": round(end - start, 3)})
    return silences


def detect_scenes(path: Path, threshold: float = 27.0) -> list[dict[str, float]]:
    video = open_video(str(path))
    manager = SceneManager()
    manager.add_detector(ContentDetector(threshold=threshold))
    manager.detect_scenes(video, show_progress=False)
    scenes = manager.get_scene_list()
    return [
        {"start": round(start.get_seconds(), 3), "end": round(end.get_seconds(), 3)}
        for start, end in scenes
    ]


def build_candidates(duration: float, silences: list[dict[str, float]], min_clip: float = 15.0, max_clip: float = 60.0) -> list[dict[str, float]]:
    """Create rough windows between detected pauses; transcript-aware boundaries come later."""
    boundaries = [0.0]
    for silence in silences:
        midpoint = (silence["start"] + silence["end"]) / 2
        if 0 < midpoint < duration:
            boundaries.append(midpoint)
    boundaries.append(duration)
    boundaries = sorted(set(boundaries))
    candidates: list[dict[str, float]] = []
    for left, right in zip(boundaries, boundaries[1:]):
        start, end = left, right
        span = end - start
        if span < min_clip:
            continue
        pieces = max(1, int((span + max_clip - 1) // max_clip))
        for part in range(pieces):
            a = start + span * part / pieces
            b = start + span * (part + 1) / pieces
            if b - a >= min_clip:
                candidates.append({"start": round(a, 3), "end": round(b, 3), "duration": round(b - a, 3), "stage": "rough_candidate"})
    return candidates


def analyze(path: Path) -> dict[str, Any]:
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Video file not found: {path}")
    metadata = probe_video(path)
    silences = detect_silences(path)
    scenes = detect_scenes(path)
    candidates = build_candidates(metadata["duration_seconds"], silences)
    return {
        "engine": "clipper-deterministic-v0.1",
        "source_file": path.name,
        "metadata": metadata,
        "scene_count": len(scenes),
        "scenes": scenes,
        "silences": silences,
        "candidate_count": len(candidates),
        "candidates": candidates,
        "limitations": [
            "Candidates are rough windows, not semantic highlight recommendations.",
            "Speech transcription, speaker identification, face tracking and historical ranking are not included in this stage.",
            "Review candidate boundaries before publishing.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze a video for Clipper's first-pass clipping pipeline.")
    parser.add_argument("video", type=Path, help="Path to a local video file")
    parser.add_argument("--output", type=Path, help="JSON output path (defaults to stdout)")
    args = parser.parse_args()
    for executable in ("ffmpeg", "ffprobe"):
        if shutil.which(executable) is None:
            print(f"Missing required executable: {executable}", file=sys.stderr)
            return 2
    try:
        result = analyze(args.video)
        rendered = json.dumps(result, indent=2)
        if args.output:
            args.output.write_text(rendered + "\n", encoding="utf-8")
            print(f"Analysis written to {args.output}")
        else:
            print(rendered)
        return 0
    except Exception as exc:
        print(f"Analysis failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
