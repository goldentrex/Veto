import { NextResponse } from "next/server";
import { spawn } from "child_process";
import path from "path";

export const dynamic = "force-dynamic";

const MAX_BODY = 32_000;

function runGate(input: string): Promise<string> {
  return new Promise((resolve, reject) => {
    const child = spawn("python3.11", [path.join(process.cwd(), "scripts", "sandbox_gate.py")], {
      cwd: process.cwd(), stdio: ["pipe", "pipe", "pipe"], timeout: 10_000,
    });
    let out = "";
    child.stdout.on("data", (d) => (out += d));
    child.on("error", reject);
    child.on("close", () => resolve(out));
    child.stdin.end(input);
  });
}

export async function POST(req: Request) {
  const raw = await req.text();
  if (raw.length > MAX_BODY) return NextResponse.json({ error: "body too large" }, { status: 413 });
  let body: unknown;
  try {
    body = JSON.parse(raw);
  } catch {
    return NextResponse.json({ error: "invalid JSON" }, { status: 400 });
  }
  const b = body as { proposal?: unknown; state?: unknown; as_if_enabled?: unknown };
  if (!b || typeof b.proposal !== "object" || typeof b.state !== "object" || Array.isArray(b.proposal) || Array.isArray(b.state))
    return NextResponse.json({ error: "need {proposal:{...}, state:{...}}" }, { status: 400 });
  try {
    const out = await runGate(JSON.stringify({ proposal: b.proposal, state: b.state, as_if_enabled: b.as_if_enabled === true }));
    return NextResponse.json(JSON.parse(out));
  } catch (e) {
    return NextResponse.json({ sandbox: true, error: String(e) }, { status: 500 });
  }
}
