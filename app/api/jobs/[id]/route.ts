import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";

export async function GET(
  _request: NextRequest,
  context: { params: Promise<{ id: string }> },
) {
  const base = process.env.CLIPPER_WORKER_URL?.replace(/\/$/, "");
  const token = process.env.CLIPPER_WORKER_TOKEN;
  if (!base || !token) {
    return NextResponse.json({ error: "Video processing is not configured." }, { status: 503 });
  }
  const { id } = await context.params;
  if (!/^[a-f0-9]{32}$/.test(id)) {
    return NextResponse.json({ error: "Invalid job ID." }, { status: 400 });
  }
  try {
    const response = await fetch(`${base}/jobs/${id}`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    const data = await response.json().catch(() => ({}));
    return NextResponse.json(data, { status: response.status });
  } catch {
    return NextResponse.json({ error: "Could not reach the processing worker." }, { status: 502 });
  }
}
