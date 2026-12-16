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
  if (!/^[a-f0-9]{32}$/.test(id) || filename !== decodeURIComponent(filename).split("/").pop()) {
    return NextResponse.json({ error: "Invalid file request." }, { status: 400 });
  }
  try {
    const response = await fetch(
      `${base}/jobs/${id}/files/${encodeURIComponent(filename)}`,
      { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    );
    if (!response.ok) {
      const data = await response.json().catch(() => ({ detail: "File unavailable." }));
      return NextResponse.json({ error: data.detail || "File unavailable." }, { status: response.status });
    }
    const headers = new Headers();
    headers.set("Content-Type", response.headers.get("content-type") || "application/octet-stream");
    headers.set("Content-Disposition", `attachment; filename="${filename.replace(/["\\\r\n]/g, "_")}"`);
    headers.set("Cache-Control", "private, no-store");
    return new NextResponse(response.body, { status: 200, headers });
  } catch {
    return NextResponse.json({ error: "Could not reach the processing worker." }, { status: 502 });
  }
}
