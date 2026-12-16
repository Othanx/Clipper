# Clipper Historical-Data Video Intelligence Engine

## Objective
Build an AI-assisted clipping engine that improves its highlight selection from historical examples and user feedback while minimizing per-video inference costs. Historical data improves selection quality; it does not make compute, storage, or bandwidth unlimited.

## Operating principles
- Prefer deterministic media analysis and open-source models over paid per-request AI APIs.
- Run expensive jobs asynchronously and support resumable processing.
- Reuse cached transcripts, scene boundaries, audio features and embeddings when source media is unchanged.
- Learn from explicit user approval, rejection, edits and (where users connect accounts and authorize access) measured clip performance.
- Never promise virality. Scores estimate editorial suitability, not future reach.
- Only analyze media the user has rights to process. Respect platform terms and privacy requirements.

## Pipeline

### 1. Ingestion and normalization
1. Accept direct uploads and explicitly supported import sources.
2. Validate ownership, file type, size, duration and media metadata.
3. Store source media in private object storage.
4. Create a durable processing job and generate a checksum.
5. Extract audio, thumbnails, timestamps, frame-rate and dimensions with FFmpeg/ffprobe.

### 2. Feature extraction
For each video, calculate:
- Speech transcript and word-level timestamps using a locally hosted speech-to-text model.
- Speaker turns and optional speaker embeddings.
- Silence, pause, speech-rate and vocal-energy features.
- Audio events and music/speech separation where useful.
- Scene boundaries and representative frames.
- Face/person locations and motion for reframing.
- Semantic embeddings for transcript segments.
- Topic changes, questions, punchlines, story resolution and standalone context.

Keep raw features linked to source timestamps so clips can be reconstructed without re-running inference.

### 3. Historical training dataset
Store examples at segment/clip level:
- Source and segment identifiers, timestamps and transcript.
- Extracted audio, visual and semantic features.
- Human selection outcome: accepted, rejected, edited or ignored.
- Rejection/edit reason when available (bad start, missing context, weak hook, speaker cut off, etc.).
- Export settings and target aspect ratio.
- Optional authorized performance outcomes: views, average watch time, completion rate, shares, saves and engagement rate, normalized by platform and account size where possible.

Separate editorial quality labels from distribution performance. A clip can be well edited but perform poorly because of audience, timing or distribution. Do not treat views alone as a quality label.

### 4. Candidate generation
Generate candidate windows using:
- Transcript sentence and paragraph boundaries.
- Speaker changes and conversational turn boundaries.
- Silence and audio-energy changes.
- Scene changes and visual action.
- Configurable duration ranges and minimum context rules.

Merge overlapping windows and retain enough context before and after the key moment.

### 5. Ranking model
Start with an interpretable weighted ranker; later train a gradient-boosted ranking model on reviewed examples.

Example normalized score:
- Hook strength: 20%
- Standalone context/completeness: 20%
- Semantic interest and novelty: 15%
- Emotional/audio dynamics: 10%
- Visual activity and face visibility: 10%
- Story payoff or useful information: 15%
- Historical user preference match: 10%

Weights are initial defaults, not universal truths. Learn per-workspace preferences only after enough feedback. Apply penalties for abrupt cut-offs, missing context, long dead air, excessive overlap, unclear speech and poor framing.

Use historical performance only as a calibrated, optional feature. Compare within similar content categories and platform contexts. Avoid leakage: never use future performance outcomes when training a model that is meant to rank clips before publication.

### 6. Clip assembly and rendering
- Snap boundaries to words, sentences and natural pauses.
- Preserve complete thoughts and avoid cutting speaker turns.
- Generate portrait, square and landscape crops.
- Track active speaker/face for reframing; provide a safe center-crop fallback.
- Generate subtitle files and styled burned-in captions.
- Render with FFmpeg using reusable export presets.
- Validate duration, audio sync, frame dimensions and output integrity.

### 7. Feedback loop
After each review, capture accepted/rejected/edited clips and optional reason codes. Periodically retrain offline after a minimum sample threshold, evaluate on a held-out dataset, compare with the current model, and promote only if it improves agreed metrics. Keep model versions and allow rollback.

## Suggested low-cost technology
- Media processing: FFmpeg and ffprobe.
- Scene detection: PySceneDetect.
- Video/audio feature extraction: OpenCV and librosa.
- Speech recognition: locally hosted Whisper-compatible model; select model size based on available CPU/GPU.
- Ranking: scikit-learn baseline, then LightGBM/XGBoost ranking if justified.
- API and job orchestration: Python worker service with a durable queue.
- Database and auth: Supabase/Postgres.
- Media storage: private object storage with lifecycle and quota policies.
- Frontend: existing Next.js application.

These are design choices, not integrations already deployed in this repository.

## Cost and scale controls
- Process low-resolution proxies for analysis; render final output only for selected clips.
- Cache by source checksum and model version.
- Batch jobs and cap concurrency according to worker capacity.
- Offer selectable quality/speed presets.
- Deduplicate repeated uploads where legally and technically appropriate.
- Enforce fair-use quotas, storage limits, queue priorities and per-user rate limits.
- Use user-owned/self-hosted compute for sustained high volume; free hosting tiers cannot promise unlimited processing.
- Keep workers stateless where possible and store job state durably so jobs can resume after interruption.

## Reliability, privacy and safety
- Private-by-default media and strict workspace ownership checks.
- Signed, expiring upload/download URLs.
- Validate file signatures, not only filename extensions; isolate media parsers and impose duration/size limits.
- Never expose service-role keys in the browser.
- Delete media and derived data according to user-configurable retention policies.
- Do not scrape private account analytics or bypass DRM/access controls.
- Provide manual review and editing; automated scores are suggestions.

## Rollout plan
1. Build a deterministic MVP: FFmpeg metadata, scene detection, silence detection and transcript segmentation.
2. Add candidate scoring with transparent feature explanations.
3. Capture user feedback and build a clean historical dataset.
4. Train and evaluate a ranking model against human-reviewed clips.
5. Add speaker-aware reframing, captions and batch rendering.
6. Add optional authorized performance analytics and careful model calibration.
7. Scale worker capacity based on measured demand and sustainable compute funding.

## Success metrics
- Human acceptance rate of suggested clips.
- Percentage of clips needing boundary edits.
- Time from upload to first preview.
- Processing cost per source-video minute.
- Render failure and retry rates.
- User retention and repeat usage.
- Performance metrics only where authorized and interpreted in context.
