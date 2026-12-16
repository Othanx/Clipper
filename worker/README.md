# Clipper media analysis worker — stage 1

This is the first deterministic processing component. It uses FFprobe/FFmpeg for media metadata and silence detection, and PySceneDetect for scene boundaries.

## Requirements
- Python 3.10+
- FFmpeg and FFprobe installed and available on PATH
- Python dependencies: `pip install -r worker/requirements.txt`

## Run
From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r worker/requirements.txt
python -m worker.clipper_worker.analyze /path/to/video.mp4 --output analysis.json
```

On Windows, activate with `.venv\\Scripts\\activate`.

## Output
The JSON report includes source metadata, detected scenes, silence intervals and rough candidate windows. These are technical candidate ranges, not AI-selected highlights. This stage does not transcribe speech, identify speakers, track faces, generate captions or render clips.

## Explainable ranking baseline

`worker/clipper_worker/rank.py` exposes `score_candidate(features)` and `rank_candidates(candidates)`. Feature values must be normalized to 0–1 by trusted extractors; missing values default to neutral (0.5), and unknown or invalid values are rejected. The score is an editorial heuristic, not a view-count or virality prediction. The ranking helper is intentionally not wired into `analyze.py` until real feature extractors exist.

Run the lightweight unit tests from the repository root:

```bash
python -m unittest discover -s worker/tests -v
```

## Optional speech transcription

The transcription stage uses faster-whisper and is deliberately optional because downloading models and running inference requires additional disk, RAM and CPU/GPU time.

```bash
pip install -r worker/requirements-transcription.txt
python -m worker.clipper_worker.transcribe /path/to/video.mp4 --model base --output transcript.json
```

Use `--language en` to force a language, or omit it for automatic detection. `--model tiny` is quicker but generally less accurate; larger models require more resources. The default is CPU with int8 quantization. The output contains segment text and word-level timestamps where available. It does not contain speaker identities. The transcript is generated locally by the worker after the model files are downloaded; no external transcription API key is required.

## Transcript-driven highlight proposals

After creating a transcript JSON file, generate and rank rough candidate moments:

```bash
python -m worker.clipper_worker.highlights transcript.json --output highlights.json
```

This baseline groups timestamped transcript segments into 15–60 second windows and ranks them with transparent text cues. It is not a trained semantic model or a prediction of views. Until dedicated extractors exist, audio dynamics, visual activity and historical preference are neutral signals.

## Run the complete local pipeline

With the optional transcription dependencies installed:

```bash
python -m worker.clipper_worker.pipeline /path/to/video.mp4 --output-dir clipper-output --model base --top 5
```

Add `--no-render` to create a report and ranked proposals without encoding MP4 files. The pipeline writes `clipper-report.json` and, when rendering is enabled, individual MP4 clips into the output directory. This is a local developer workflow; the dashboard and hosted job queue are not connected yet.


## Self-hosted worker API

The repository now includes an authenticated FastAPI service that accepts video uploads, stores jobs and outputs on a persistent local volume, and runs the processing pipeline in a background task. It is a single-process starter service, not a horizontally scalable queue.

Install and start it on a server/container with FFmpeg and FFprobe installed:

```bash
pip install -r worker/requirements-api.txt
export CLIPPER_API_TOKEN="generate-a-long-random-secret"
export CLIPPER_DATA_DIR="/var/lib/clipper"
uvicorn worker.clipper_worker.api:app --host 0.0.0.0 --port 8000
```

Upload a video with an authenticated multipart request:

```bash
curl -X POST "http://localhost:8000/jobs?model=base&top=5" \
  -H "Authorization: Bearer $CLIPPER_API_TOKEN" \
  -F "video=@interview.mp4"
```

Use the returned job ID with `GET /jobs/{id}` to check status. When complete, the report lists MP4 clips and SRT/VTT sidecars; download a file through `GET /jobs/{id}/files/{filename}` using the same bearer token.

Configuration:
- `CLIPPER_API_TOKEN`: required private bearer token.
- `CLIPPER_DATA_DIR`: persistent private data directory; default `clipper-data`.
- `CLIPPER_MAX_UPLOAD_BYTES`: upload cap; default 500 MiB.
- `CLIPPER_MAX_DURATION_SECONDS`: duration cap; default 7,200 seconds.

The API validates uploaded media with FFprobe, restricts file extensions and output names, and never fetches arbitrary remote URLs. Keep it behind HTTPS and a trusted reverse proxy. Use a persistent encrypted volume, backups, authentication, rate limits and network restrictions in production. This starter runs jobs in the API process; a restart can interrupt work, and it is not yet a distributed queue. The Next.js dashboard is not yet connected to this API.

## Captions

The complete pipeline now writes an SRT and WebVTT caption file beside each rendered MP4. Captions use word timestamps when available and fall back to segment-level timestamps. They are clip-relative, grouped into short readable cues, and should be proofread before publishing.

## Optional speaker diarization

Speaker diarization is an opt-in stage because the model is large and requires Hugging Face access:

```bash
pip install -r worker/requirements-speakers.txt
export HF_TOKEN="your_private_hugging_face_token"
python -m worker.clipper_worker.pipeline video.mp4 --output-dir clipper-output --diarize
```

Accept the selected model's terms on Hugging Face before running. Keep `HF_TOKEN` in the worker's private environment; never commit it to GitHub or expose it in browser code. The diarization model assigns estimated speaker IDs to transcript segments; it does not identify real people by name. If you omit `--diarize`, the pipeline skips this optional model entirely.

## Safety
Run on trusted files in an isolated worker. Validate uploads by file signature and enforce size/duration limits before processing. Do not expose this CLI as a public endpoint without authentication, authorization, rate limits, resource limits and private temporary storage.
