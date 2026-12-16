"""End-to-end local pipeline: inspect, transcribe, rank, and optionally render clips."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .analyze import analyze
from .captions import build_caption_cues, render_srt, render_vtt
from .highlights import propose_highlights
from .transcribe import transcribe_video


def render_clip(source: Path, candidate: dict[str, Any], destination: Path) -> None:
    """Render one ranked candidate to MP4 using accurate re-encoding."""
    start = float(candidate["start"])
    duration = float(candidate["end"]) - start
    if start < 0 or duration <= 0:
        raise ValueError("Candidate has invalid clip timing.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-ss", f"{start:.3f}", "-i", str(source), "-t", f"{duration:.3f}",
            "-map", "0:v:0", "-map", "0:a?",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-movflags", "+faststart", str(destination),
        ],
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "FFmpeg clip rendering failed.")


def process_video(
    source: Path,
    output_dir: Path,
    model_size: str = "base",
    language: str | None = None,
    top_n: int = 5,
    render: bool = True,
    diarize: bool = False,
) -> dict[str, Any]:
    if top_n < 1 or top_n > 50:
        raise ValueError("top_n must be between 1 and 50.")
    if not source.exists() or not source.is_file():
        raise FileNotFoundError(f"Video file not found: {source}")
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise RuntimeError("FFmpeg and FFprobe must be installed and available on PATH.")

    output_dir.mkdir(parents=True, exist_ok=True)
    media_report = analyze(source)
    transcript = transcribe_video(source, model_size=model_size, language=language)
    if diarize:
        from .diarize import diarize_video
        speaker_result = diarize_video(source, transcript["segments"])
        transcript["segments"] = speaker_result["segments"]
        transcript["speaker_diarization"] = {
            "speaker_count": speaker_result["speaker_count"],
            "speaker_turns": speaker_result["speaker_turns"],
            "model": speaker_result["model"],
        }
    ranked = propose_highlights(transcript["segments"])
    selected = ranked[:top_n]
    rendered = []
    if render:
        for index, candidate in enumerate(selected, start=1):
            filename = f"clip-{index:02d}-{int(candidate['start'] * 1000)}ms.mp4"
            destination = output_dir / filename
            render_clip(source, candidate, destination)
            cues = build_caption_cues(
                transcript["segments"],
                clip_start=float(candidate["start"]),
                clip_end=float(candidate["end"]),
            )
            srt_name = destination.with_suffix(".srt").name
            vtt_name = destination.with_suffix(".vtt").name
            (output_dir / srt_name).write_text(render_srt(cues), encoding="utf-8")
            (output_dir / vtt_name).write_text(render_vtt(cues), encoding="utf-8")
            rendered.append({
                **candidate, "file": filename,
                "captions_srt": srt_name, "captions_vtt": vtt_name,
            })

    return {
        "engine": "clipper-local-pipeline-v0.1",
        "source_file": source.name,
        "media": media_report,
        "transcript": transcript,
        "candidate_count": len(ranked),
        "selected_count": len(selected),
        "clips": rendered,
        "ranked_candidates": selected,
        "limitations": [
            "Speech recognition and heuristic ranking require human review.",
            "Captions are exported as SRT and WebVTT sidecars; they are not burned into the MP4.",
            "Rendering is CPU-intensive and requires FFmpeg with libx264 and AAC support.",
            "Speaker diarization is optional and runs only when explicitly enabled with approved model access.",
            "The starter worker API uses in-process background tasks, not a durable distributed queue.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Clipper's local video-to-highlight pipeline.")
    parser.add_argument("video", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("clipper-output"))
    parser.add_argument("--model", default="base", choices=["tiny", "base", "small", "medium", "large-v3"])
    parser.add_argument("--language", help="Optional language code, e.g. en")
    parser.add_argument("--top", type=int, default=5, help="Maximum number of clips to render (1–50)")
    parser.add_argument("--no-render", action="store_true", help="Only analyze and rank; do not render MP4 files")
    parser.add_argument("--diarize", action="store_true", help="Enable optional pyannote speaker diarization (requires HF_TOKEN and model access)")
    args = parser.parse_args()
    try:
        report = process_video(
            args.video, args.output_dir, model_size=args.model,
            language=args.language, top_n=args.top, render=not args.no_render,
            diarize=args.diarize,
        )
        report_path = args.output_dir / "clipper-report.json"
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Pipeline report written to {report_path}")
        print(f"Ranked {report['candidate_count']} candidates; selected {report['selected_count']}.")
        return 0
    except Exception as exc:
        print(f"Pipeline failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
