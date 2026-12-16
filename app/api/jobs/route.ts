import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";

function workerConfig() {
  const base = process.env.CLIPPER_WORKER_URL?.replace(/\/$/, "");
  const token = process.env.CLIPPER_WORKER_TOKEN;
  if (!base || !token) {
    return null;
  }
  return { base, token };
}

export async function POST(request: NextRequest) {
  const config = workerConfig();
  if (!config) {
    return NextResponse.json(
      { error: "Video processing is not configured on this deployment yet." },
      { status: 503 },
    );
  }

  const incoming = await request.formData();
  const video = incoming.get("video");
  if (!(video instanceof File)) {
    return NextResponse.json({ error: "Choose a video file first." }, { status: 400 });
  }

  const outgoing = new FormData();
  outgoing.append("video", video, video.name);
  const model = incoming.get("model");
  const top = incoming.get("top");
  const params = new URLSearchParams({
    model: typeof model === "string" ? model : "base",
    top: typeof top === "string" ? top : "5",
  });

  try {
    const response = await fetch(`${config.base}/jobs?${params.toString()}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${config.token}` },
      body: outgoing,
      cache: "no-store",
    });
    const data = await response.json().catch(() => ({}));
    return NextResponse.json(data, { status: response.status });
  } catch {
    return NextResponse.json({ error: "Could not reach the Clipper processing worker." }, { status: 502 });
  }
}
