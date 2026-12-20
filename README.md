# Clipper

Clipper is an AI-assisted video repurposing workspace. The repository contains a Next.js dashboard, a Python processing pipeline and an authenticated worker API.

## Current capabilities

- Responsive Next.js dashboard with real upload and job-status UI.
- Next.js server routes proxy uploads, job polling and output downloads; worker credentials stay server-side.
- Python pipeline for media inspection, speech transcription, heuristic highlight ranking and MP4 rendering.
- SRT and WebVTT caption sidecars for generated clips.
- Optional speaker diarization through pyannote (requires separate model access approval and a private Hugging Face token).
- FastAPI worker API with bearer-token authentication, file validation, upload/duration limits and SQLite job tracking.
- GitHub Actions checks for Python worker tests and the Next.js production build.

## Connect the dashboard to a worker

The web app expects these server-only environment variables:

- `CLIPPER_WORKER_URL`: base URL of the worker API, without a trailing slash.
- `CLIPPER_WORKER_TOKEN`: same private token configured as `CLIPPER_API_TOKEN` on the worker.

Copy `.env.example` to `.env.local` for local development. Never use a `NEXT_PUBLIC_` prefix for the worker token.

Install and start the worker on a machine/container with FFmpeg and FFprobe installed:

```bash
pip install -r worker/requirements-api.txt
export CLIPPER_API_TOKEN="use-a-long-random-secret"
export CLIPPER_DATA_DIR="/persistent/clipper-data"
uvicorn worker.clipper_worker.api:app --host 0.0.0.0 --port 8000
```

Set `CLIPPER_WORKER_URL` and `CLIPPER_WORKER_TOKEN` in the Next.js server environment, then deploy the web app. The browser uploads to the Next.js route; the route forwards the file to the worker without exposing the token.

See [worker/README.md](worker/README.md) for API endpoints, limits, testing and operational notes.

## Verify locally

```bash
python -m pip install -r worker/requirements-api.txt
python -m compileall -q worker
python -m unittest discover -s worker/tests -v
npm install
npm run build
```

GitHub Actions runs the Python test suite and Next.js production build on relevant pushes and pull requests.

## Deploy a free worker test service (Render)

A Render Blueprint is included at [render.yaml](render.yaml) for a **free-tier test deployment** of the authenticated worker API. To deploy it, connect the `Othanx/Clipper` GitHub repository in Render and choose **New → Blueprint**. Render generates the private `CLIPPER_API_TOKEN` value. Copy that value from the Render service's environment settings into the Vercel project's server-only `CLIPPER_WORKER_TOKEN`, and set `CLIPPER_WORKER_URL` to the worker's HTTPS `onrender.com` URL (without a trailing slash). Never expose the token as a `NEXT_PUBLIC_` variable.

This free test service has strict limits (100 MiB uploads, 10-minute videos, one active job). Free Render web services sleep when idle and have ephemeral filesystems; job records and rendered outputs can be lost on restarts, sleep, or redeploys. The 512 MiB RAM free instance may not reliably run Whisper's larger models. This is for testing only, not reliable production processing or unlimited use. Render's free tier does not include persistent disks or background-worker instances. See [Render's free service limits](https://render.com/docs/free).

## Free-tier policy and limitations

Clipper is being built with free and open-source components wherever practical. GitHub Actions can run CI on its applicable free allowance, and local development does not require paid services. A hosted worker still needs CPU/GPU time, persistent storage and bandwidth. Free hosting tiers have quotas, sleep limits and resource constraints; **unlimited AI video processing for free is not technically or commercially realistic**.

The current FastAPI service uses in-process background tasks and SQLite. It is a single-instance development deployment, not a durable distributed queue. Restarting the worker can interrupt active jobs. Before production use, add durable queueing, user authentication/authorization, quotas, rate limiting, private object storage, retention/deletion controls, HTTPS and monitoring.

The current highlight ranking is an explainable heuristic baseline, not a trained viral-prediction model. Transcripts, clip boundaries and speaker labels require human review. The system does not bypass DRM or access controls. Only process media users have rights to use, and respect platform terms.

## Roadmap

1. Durable queue and persistent storage.
2. User accounts, project ownership and quotas.
3. Browser-based clip preview and editing.
4. Caption styling, vertical reframing and more export presets.
5. Historical feedback learning and optional authorized performance analytics.
6. Team workflows and supported publishing integrations.
