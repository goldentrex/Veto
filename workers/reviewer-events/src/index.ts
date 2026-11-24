const API = "https://api.qoder.com";
const CHAMPIONS = new Set(["veto-chart-analyst", "veto-flow-analyst", "veto-red-team"]);
const MAX_RESPONSE_BYTES = 4 * 1024 * 1024;

function object(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? value as Record<string, unknown> : null;
}

function result(status: number, body: unknown): Response {
  return Response.json(body, {status, headers: {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}});
}

async function boundedJson(response: Response): Promise<unknown> {
  if (!response.body) throw new Error("empty_response");
  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let length = 0;
  try {
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      length += value.byteLength;
      if (length > MAX_RESPONSE_BYTES) {
        await reader.cancel();
        throw new Error("response_too_large");
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(length);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return JSON.parse(new TextDecoder("utf-8", {fatal: true, ignoreBOM: false}).decode(bytes));
}

async function bearerMatches(header: string | null, expected: string): Promise<boolean> {
  const match = header?.match(/^Bearer ([^\s]{1,1024})$/i);
  if (!match) return false;
  const encoder = new TextEncoder();
  const [provided, wanted] = await Promise.all([
    crypto.subtle.digest("SHA-256", encoder.encode(match[1])),
    crypto.subtle.digest("SHA-256", encoder.encode(expected)),
  ]);
  return crypto.subtle.timingSafeEqual(provided, wanted);
}

async function upstream(path: string, token: string): Promise<Record<string, unknown>> {
  const response = await fetch(API + path, {
    method: "GET",
    redirect: "error",
    headers: {Authorization: `Bearer ${token}`, Accept: "application/json"},
    signal: AbortSignal.timeout(5000),
  });
  if (!response.ok) {
    await response.body?.cancel();
    throw new Error("upstream_unavailable");
  }
  const body = object(await boundedJson(response));
  if (!body) throw new Error("upstream_malformed");
  return body;
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    const match = url.pathname.match(/^\/api\/v1\/forward\/sessions\/(sess_[A-Za-z0-9]+)\/events$/);
    if (!match) return result(404, {error: "not_found"});
    if (request.method !== "GET") return result(405, {error: "read_only"});
    const allowed = new Set(["limit", "order", "after_id"]);
    const after = url.searchParams.get("after_id");
    if ([...url.searchParams.keys()].some(key => !allowed.has(key) || url.searchParams.getAll(key).length !== 1)
        || url.searchParams.get("limit") !== "100" || url.searchParams.get("order") !== "asc"
        || (after !== null && !/^evt_[A-Za-z0-9]+$/.test(after))) {
      return result(400, {error: "invalid_query"});
    }
    const expiry = Date.parse(env.READER_EXPIRES_AT);
    if (typeof env.READER_AUTH_TOKEN !== "string" || env.READER_AUTH_TOKEN.length < 32
        || typeof env.QODER_PAT !== "string" || !env.QODER_PAT
        || !Number.isFinite(expiry) || Date.now() >= expiry
        || !/^idn_[A-Za-z0-9]+$/.test(env.VETO_IDENTITY_ID)
        || !/^tmpl_[A-Za-z0-9]+$/.test(env.VETO_TEMPLATE_ID)
        || !/^sched_[A-Za-z0-9]+$/.test(env.VETO_SCHEDULE_ID)) {
      return result(503, {error: "access_unavailable"});
    }
    if (!await bearerMatches(request.headers.get("authorization"), env.READER_AUTH_TOKEN)) {
      return result(401, {error: "unauthorized"});
    }
    try {
      const session = await upstream(`/api/v1/forward/sessions/${match[1]}`, env.QODER_PAT);
      if (session.id !== match[1] || session.identity_id !== env.VETO_IDENTITY_ID
          || object(session.template)?.id !== env.VETO_TEMPLATE_ID
          || object(session.metadata)?.schedule_id !== env.VETO_SCHEDULE_ID) {
        return result(403, {error: "session_outside_veto"});
      }
      const page = await upstream(url.pathname + url.search, env.QODER_PAT);
      if (!Array.isArray(page.data) || typeof page.has_more !== "boolean") throw new Error("invalid_page");
      const rows = page.data.map(object);
      if (rows.some(row => !row || typeof row.id !== "string" || !/^evt_[A-Za-z0-9]+$/.test(row.id))) {
        throw new Error("invalid_event");
      }
      const next = rows.length ? rows[rows.length - 1]?.id : null;
      if (page.has_more && !next) throw new Error("missing_cursor");
      const reviews = rows.filter(row => row?.type === "agent.thread_message_received"
        && row.session_id === match[1] && typeof row.from_template_name === "string"
        && CHAMPIONS.has(row.from_template_name)).map(row => ({
          id: row!.id, session_id: row!.session_id, type: row!.type,
          from_template_name: row!.from_template_name,
          from_session_thread_id: row!.from_session_thread_id,
          processed_at: row!.processed_at, content: row!.content,
        }));
      console.log(JSON.stringify({event: "reviewer_event_read", outcome: "ok", count: reviews.length}));
      return result(200, {data: reviews, has_more: page.has_more, next_after_id: next});
    } catch {
      console.error(JSON.stringify({event: "reviewer_event_read", outcome: "upstream_unavailable"}));
      return result(502, {error: "reviewer_feed_unavailable"});
    }
  },
} satisfies ExportedHandler<Env>;
