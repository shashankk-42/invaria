// Bound request bodies before forwarding them to the API.
export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';
const MULTIPART_LIMIT = 38_000_000;
const JSON_LIMIT = 64 * 1024;

function errorResponse(detail: string, status: number) {
  return Response.json({ detail }, { status, headers: { 'cache-control': 'no-store' } });
}

async function proxy(request: Request, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const origin = request.headers.get('origin');
  if (origin && (!URL.canParse(origin) || new URL(origin).host !== request.headers.get('host'))) {
    return errorResponse('Origin is not allowed.', 403);
  }
  if (path.some(part => part === '..' || part === '.' || /[\\/]/.test(part))) {
    return errorResponse('Invalid API path.', 400);
  }
  const mediaType = request.headers.get('content-type')?.split(';', 1)[0]?.trim().toLowerCase();
  const isUpload = request.method === 'POST' && ['scans', 'network-scans'].includes(path.join('/')) && mediaType === 'multipart/form-data';
  const limit = isUpload ? MULTIPART_LIMIT : JSON_LIMIT;
  const declared = request.headers.get('content-length');
  if (declared !== null && !/^\d+$/.test(declared)) {
    return errorResponse('Invalid content length.', 400);
  }
  if (declared !== null && Number(declared) > limit) {
    return errorResponse('Request body exceeds its size limit.', 413);
  }
  const controller = new AbortController();
  const upstreamDeadline = AbortSignal.timeout(90_000);
  const signal = AbortSignal.any([request.signal, controller.signal, upstreamDeadline]);
  let size = 0;
  let failure = 0;
  const bodyTimer = request.body ? setTimeout(() => {
    failure = 408;
    controller.abort();
  }, 60_000) : undefined;
  const reader = request.body?.getReader();
  const body = reader ? new ReadableStream<Uint8Array>({
    async pull(stream) {
      try {
        const next = await reader.read();
        if (next.done) {
          clearTimeout(bodyTimer);
          stream.close();
          return;
        }
        size += next.value.byteLength;
        if (size > limit) {
          failure = 413;
          controller.abort();
          stream.error(new Error('Request exceeds body limit.'));
          await reader.cancel();
          return;
        }
        stream.enqueue(next.value);
      } catch {
        stream.error(new Error('Request body interrupted.'));
        controller.abort();
      }
    },
    cancel() { return reader.cancel(); },
  }) : undefined;
  const headers = new Headers();
  for (const name of ['content-type']) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const serviceToken = process.env.INVARIA_API_TOKEN;
  if (serviceToken) headers.set('authorization', `Bearer ${serviceToken}`);
  // Fixed origin and encoded path prevent the proxy becoming an arbitrary URL fetcher.
  const base = process.env.INVARIA_API_URL || 'http://127.0.0.1:8000';
  const target = `${base}/api/${path.map(encodeURIComponent).join('/')}${new URL(request.url).search}`;
  try {
    const upstream = await fetch(target, {
      method: request.method, headers, body, signal,
      redirect: 'manual', cache: 'no-store', duplex: 'half',
    } as RequestInit & { duplex: 'half' });
    const responseHeaders = new Headers();
    for (const name of ['content-type', 'content-disposition', 'cache-control', 'x-content-type-options', 'www-authenticate']) {
      const value = upstream.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
  } catch {
    if (failure === 413) return errorResponse('Request body exceeds its size limit.', 413);
    if (failure === 408) return errorResponse('Request body timed out.', 408);
    if (upstreamDeadline.aborted) return errorResponse('API request timed out.', 504);
    return errorResponse('API request could not complete.', 502);
  } finally {
    clearTimeout(bodyTimer);
  }
}

export { proxy as GET, proxy as POST, proxy as PATCH, proxy as DELETE };
