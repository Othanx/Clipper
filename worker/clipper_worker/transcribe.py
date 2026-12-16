"""Optional speech transcription stage powered by faster-whisper.

Install worker/requirements-transcription.txt separately because model inference
has substantial CPU, RAM, disk and model-download costs.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def extract_audio(source: Path, destination: Path) -> None:
    result = subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source),
        "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(destination),
    ], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "Could not extract audio from video.")


def serialize_segments(segments: Any) -> list[dict[str, Any]]:
    """Convert faster-whisper segment objects into stable JSON-safe records."""
    output: list[dict[str, Any]] = []
    for segment in segments:
        words = []
        for word in (getattr(segment, "words", None) or []):
            words.append({
                "start": round(float(word.start), 3),
                "end": round(float(word.end), 3),
                "text": str(word.word),
                "probability": round(float(word.probability), 4),
            })
        output.append({
            "start": round(float(segment.start), 3),
            "end": round(float(segment.end), 3),
            "text": str(segment.text).strip(),
            "average_log_probability": round(float(segment.avg_logprob), 4),
            "no_speech_probability": round(float(segment.no_speech_prob), 4),
            "words": words,
        })
    return output


def transcribe_video(
    source: Path,
    model_size: str = "base",
    language: str | None = None,
    device: str = "cpu",
    compute_type: str = "int8",
    word_timestamps: bool = True,
) -> dict[str, Any]:
    if not source.exists() or not source.is_file():
        raise FileNotFoundError(f"Video file not found: {source}")
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "Transcription dependencies are missing. Install with: "
            "pip install -r worker/requirements-transcription.txt"
        ) from exc

    with tempfile.TemporaryDirectory(prefix="clipper-audio-") as temp_dir:
        audio_path = Path(temp_dir) / "audio.wav"
        extract_audio(source, audio_path)
        model = WhisperModel(model_size, device=device, compute_type=compute_type)
        segments_iter, info = model.transcribe(
            str(audio_path),
            language=language,
            word_timestamps=word_timestamps,
            vad_filter=True,
            beam_size=5,
        )
        # faster-whisper performs inference lazily; consume the generator before
        # the temporary audio file is removed.
        segments = serialize_segments(list(segments_iter))
        return {
            "engine": "faster-whisper",
            "model": model_size,
            "language": info.language,
            "language_probability": round(float(info.language_probability), 4),
            "duration_seconds": round(float(info.duration), 3),
            "segments": segments,
            "segment_count": len(segments),
            "word_timestamps_enabled": word_timestamps,
            "limitations": [
                "Automatic speech recognition can mishear names, accents, slang and noisy speech.",
                "This stage does not identify or diarize speakers.",
                "Review transcript and word timings before using them for captions or edits.",
            ],
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="Transcribe speech from a local video file.")
    parser.add_argument("video", type=Path)
    parser.add_argument("--output", type=Path, help="JSON output path (defaults to stdout)")
    parser.add_argument("--model", default="base", choices=["tiny", "base", "small", "medium", "large-v3"])
    parser.add_argument("--language", help="Optional language code, e.g. en; omit for detection")
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    parser.add_argument("--compute-type", default="int8")
    parser.add_argument("--no-word-timestamps", action="store_true")
    args = parser.parse_args()
    if shutil.which("ffmpeg") is None:
        print("Missing required executable: ffmpeg", file=sys.stderr)
        return 2
    try:
        result = transcribe_video(
            args.video, model_size=args.model, language=args.language,
            device=args.device, compute_type=args.compute_type,
            word_timestamps=not args.no_word_timestamps,
        )
        rendered = json.dumps(result, indent=2, ensure_ascii=False)
        if args.output:
            args.output.write_text(rendered + "\n", encoding="utf-8")
            print(f"Transcript written to {args.output}")
        else:
            print(rendered)
        return 0
    except Exception as exc:
        print(f"Transcription failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
