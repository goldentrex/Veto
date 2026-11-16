import { NextResponse } from "next/server";
import { loadCockpit } from "@/lib/cockpit";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    return NextResponse.json(await loadCockpit());
  } catch (error) {
    return NextResponse.json({ error: "cockpit adapter failed", details: String(error) }, { status: 500 });
  }
}
