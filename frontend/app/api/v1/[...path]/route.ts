import { NextRequest } from "next/server";

type Context = { params: Promise<{ path: string[] }> };
const bodyLimit = 8192;

async function readBody(request: NextRequest) {
  if (Number(request.headers.get("content-length")) > bodyLimit) return null;
  if (!request.body) return "";
  const reader = request.body.getReader();
  const decoder = new TextDecoder();
  let size = 0;
  let body = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) return body + decoder.decode();
    size += value.length;
    if (size > bodyLimit) {
      await reader.cancel();
      return null;
    }
    body += decoder.decode(value, { stream: true });
  }
}

async function proxy(request: NextRequest, context: Context): Promise<Response> {
  const { path } = await context.params;
  const upstream = (process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8006").replace(/\/$/, "");
  const endpoint = path.map(encodeURIComponent).join("/");
  const headers = new Headers();
  for (const name of ["Content-Type", "X-Demo-Session", "Idempotency-Key"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  try {
    const body = request.method === "GET" ? undefined : await readBody(request);
    if (body === null) return Response.json({ detail: "The request body exceeds the 8 KiB limit." }, { status: 413 });
    const response = await fetch(`${upstream}/api/v1/${endpoint}${request.nextUrl.search}`, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
      signal: request.signal,
    });
    const responseHeaders = new Headers({ "Cache-Control": "no-store" });
    for (const name of ["Content-Type", "Content-Disposition"]) {
      const value = response.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    return new Response(response.body, { status: response.status, headers: responseHeaders });
  } catch {
    return Response.json({ detail: "The analysis service is temporarily unavailable." }, { status: 502 });
  }
}

export { proxy as GET, proxy as POST };
