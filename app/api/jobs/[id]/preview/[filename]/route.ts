import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";

export async function GET(
  _request: NextRequest,
  context: { params: Promise<{ id: string; filename: string }> },
) {
  const base = process.env.CLIPPER_WORKER_URL?.replace(/\/$/, "");
  const token = process.env.CLIPPER_WORKER_TOKEN;
  if (!base || !token) {
    return NextResponse.json({ error: "Video processing is not configured." }, { status: 503 });
  }
  const { id, filename } = await context.params;
  if (!/^[a-f0-9]{32}$/.test(id) || !/^clip-[A-Za-z0-9._-]+\.mp4$/.test(filename)) {
    return NextResponse.json({ error: "Invalid preview request." }, { status: 400 });
  }
  try {
    const response = await fetch(
      `${base}/jobs/${id}/files/${encodeURIComponent(filename)}`,
      { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    );
    if (!response.ok) {
      return NextResponse.json({ error: "Preview is not available." }, { status: response.status });
    }
    return new NextResponse(response.body, {
      status: 200,
      headers: {
        "Content-Type": "video/mp4",
        "Content-Disposition": "inline",
        "Cache-Control": "private, no-store",
      },
    });
  } catch {
    return NextResponse.json({ error: "Could not reach the processing worker." }, { status: 502 });
  }
}
