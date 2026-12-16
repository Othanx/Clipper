# Clipper

AI-first video repurposing workspace. The current repository begins with a responsive Next.js dashboard and product foundation.

## Current status
The dashboard is a frontend preview. Upload and URL actions create local UI records only; they do not upload, download, transcribe, clip, render or export video. Demo rows are sample data.

## Run
Use Node.js 20.9+, run npm install, then npm run dev and open http://localhost:3000.

## Roadmap
1. Supabase authentication, database and private storage.
2. Secure uploads and media validation.
3. Background processing jobs.
4. Transcription, speaker segmentation and AI highlight suggestions.
5. Clip editor, captions, reframing and rendering.
6. Collaboration, analytics, quotas and supported publishing integrations.

Free tiers are suitable for prototyping, not unlimited video processing. Media compute, storage, bandwidth and AI inference have real costs. Only process content users have rights to use; respect copyright and platform terms. Never commit secrets.