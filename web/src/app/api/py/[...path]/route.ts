import { NextRequest, NextResponse } from "next/server";

const BACKEND_CANDIDATES = process.env.BACKEND_URL
  ? [process.env.BACKEND_URL]
  : ["http://127.0.0.1:8004", "http://127.0.0.1:8000"];

const FORWARDED_HEADERS = [
  "authorization",
  "x-tenant-id",
  "x-api-key",
  "x-admin-key",
  "x-forwarded-for",
];

function buildForwardHeaders(req: NextRequest, withJsonContentType = false): Record<string, string> {
  const out: Record<string, string> = {};
  if (withJsonContentType) {
    out["Content-Type"] = req.headers.get("content-type") || "application/json";
  }
  for (const name of FORWARDED_HEADERS) {
    const val = req.headers.get(name);
    if (val) out[name] = val;
  }
  return out;
}

async function fetchBackend(pathWithQuery: string, init: RequestInit): Promise<Response> {
  let lastError: unknown;
  for (const base of BACKEND_CANDIDATES) {
    try {
      return await fetch(`${base}/${pathWithQuery}`, { ...init, cache: "no-store" });
    } catch (err) {
      lastError = err;
    }
  }
  throw lastError instanceof Error ? lastError : new Error("All backend candidates unreachable");
}

export async function GET(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  try {
    const res = await fetchBackend(`${path.join("/")}${req.nextUrl.search}`, {
      headers: buildForwardHeaders(req),
    });
    const text = await res.text();
    return new NextResponse(text, {
      status: res.status,
      headers: { "Content-Type": res.headers.get("Content-Type") || "application/json" },
    });
  } catch (err: unknown) {
    return NextResponse.json(
      { detail: `Proxy GET failed: ${(err as Error).message}` },
      { status: 502 }
    );
  }
}

export async function POST(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  const joined = path.join("/");
  if (joined === "rag/ingest") {
    return NextResponse.json(
      { detail: "Ingestion endpoint is blocked via web proxy" },
      { status: 403 }
    );
  }
  try {
    const bodyText = await req.text();
    const res = await fetchBackend(`${joined}${req.nextUrl.search}`, {
      method: "POST",
      headers: buildForwardHeaders(req, true),
      body: bodyText,
    });
    if (res.headers.get("Content-Type")?.includes("text/event-stream") && res.body) {
      return new Response(res.body, {
        status: res.status,
        headers: {
          "Content-Type": "text/event-stream",
          "Cache-Control": "no-cache, no-transform",
          Connection: "keep-alive",
        },
      });
    }

    const text = await res.text();
    return new NextResponse(text, {
      status: res.status,
      headers: { "Content-Type": res.headers.get("Content-Type") || "application/json" },
    });
  } catch (err: unknown) {
    return NextResponse.json(
      { detail: `Proxy POST failed: ${(err as Error).message}` },
      { status: 502 }
    );
  }
}

export async function DELETE(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  try {
    const res = await fetchBackend(`${path.join("/")}${req.nextUrl.search}`, {
      method: "DELETE",
      headers: buildForwardHeaders(req),
    });
    const text = await res.text();
    return new NextResponse(text, {
      status: res.status,
      headers: { "Content-Type": res.headers.get("Content-Type") || "application/json" },
    });
  } catch (err: unknown) {
    return NextResponse.json(
      { detail: `Proxy DELETE failed: ${(err as Error).message}` },
      { status: 502 }
    );
  }
}
