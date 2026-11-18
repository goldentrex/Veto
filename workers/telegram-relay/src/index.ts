// Send-only Telegram relay: the bot token and destination chat live exclusively in
// Worker secrets. Callers authenticate with a relay key that can only post alerts
// to the pinned chat — it cannot read messages or control the bot.

interface Env {
  RELAY_AUTH_TOKEN: string;
  TELEGRAM_BOT_TOKEN: string;
  TELEGRAM_CHAT_ID: string;
}

const MAX_BODY_BYTES = 8192;
const MAX_TEXT_CHARS = 4000;
const textEncoder = new TextEncoder();

type TimingSafeSubtleCrypto = SubtleCrypto & {
  timingSafeEqual(
    first: ArrayBuffer | ArrayBufferView,
    second: ArrayBuffer | ArrayBufferView,
  ): boolean;
};

function logEvent(event: Record<string, string | number>): void {
  console.log(JSON.stringify(event));
}

export async function bearerMatches(
  authorization: string | null,
  expected: string,
): Promise<boolean> {
  const match = authorization?.match(/^Bearer ([^\s]{1,1024})$/i);
  if (!match) {
    return false;
  }
  const [candidateDigest, expectedDigest] = await Promise.all([
    crypto.subtle.digest("SHA-256", textEncoder.encode(match[1])),
    crypto.subtle.digest("SHA-256", textEncoder.encode(expected)),
  ]);
  const subtle = crypto.subtle as TimingSafeSubtleCrypto;
  return subtle.timingSafeEqual(candidateDigest, expectedDigest);
}

function jsonError(status: number, code: string): Response {
  return Response.json({ error: code }, { status });
}

export function validateText(body: unknown): string | null {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    return null;
  }
  const text = (body as Record<string, unknown>).text;
  if (typeof text !== "string" || text.length === 0 || text.length > MAX_TEXT_CHARS) {
    return null;
  }
  return text;
}

async function readText(request: Request): Promise<string | null> {
  const contentType = request.headers.get("content-type") ?? "";
  if (!contentType.toLowerCase().startsWith("application/json")) {
    return null;
  }
  const declaredLength = Number(request.headers.get("content-length"));
  if (Number.isFinite(declaredLength) && declaredLength > MAX_BODY_BYTES) {
    return null;
  }
  if (!request.body) {
    return null;
  }
  const reader = request.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) {
        break;
      }
      total += value.byteLength;
      if (total > MAX_BODY_BYTES) {
        await reader.cancel();
        return null;
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
  } catch {
    return null;
  }
  return validateText(parsed);
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    if (url.pathname !== "/send") {
      return jsonError(404, "not_found");
    }
    if (request.method !== "POST") {
      return new Response(null, { status: 405, headers: { Allow: "POST" } });
    }
    if (
      typeof env.RELAY_AUTH_TOKEN !== "string" ||
      env.RELAY_AUTH_TOKEN.length < 32 ||
      typeof env.TELEGRAM_BOT_TOKEN !== "string" ||
      !/^[0-9]+:[A-Za-z0-9_-]+$/.test(env.TELEGRAM_BOT_TOKEN) ||
      typeof env.TELEGRAM_CHAT_ID !== "string" ||
      !/^[0-9]+$/.test(env.TELEGRAM_CHAT_ID)
    ) {
      logEvent({ event: "configuration_error", outcome: "missing_secret" });
      return jsonError(503, "service_unavailable");
    }
    if (!(await bearerMatches(request.headers.get("authorization"), env.RELAY_AUTH_TOKEN))) {
      logEvent({ event: "authentication", outcome: "denied" });
      return new Response(JSON.stringify({ error: "unauthorized" }), {
        status: 401,
        headers: {
          "Content-Type": "application/json",
          "WWW-Authenticate": 'Bearer realm="veto-telegram-relay"',
        },
      });
    }
    const text = await readText(request);
    if (text === null) {
      return jsonError(400, "invalid_request");
    }
    const started = Date.now();
    let upstream: Response;
    try {
      upstream = await fetch(
        `https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID, text }),
        },
      );
    } catch {
      // The request URL carries the bot token; never surface error details.
      logEvent({ event: "relay_send", outcome: "upstream_unavailable", latency_ms: Date.now() - started });
      return Response.json({ ok: false, description: "upstream_unavailable" }, { status: 502 });
    }
    let result: unknown;
    try {
      result = await upstream.json();
    } catch {
      logEvent({ event: "relay_send", outcome: "upstream_invalid_json", latency_ms: Date.now() - started });
      return Response.json({ ok: false, description: "upstream_invalid_json" }, { status: 502 });
    }
    const ok = typeof result === "object" && result !== null && (result as Record<string, unknown>).ok === true;
    logEvent({ event: "relay_send", outcome: ok ? "ok" : "telegram_rejected", latency_ms: Date.now() - started });
    // Pass Telegram's verdict through verbatim so the caller can confirm message_id and chat.
    return Response.json(result, { status: upstream.ok ? 200 : 502 });
  },
};