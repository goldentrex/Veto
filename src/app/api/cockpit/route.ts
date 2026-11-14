import { NextResponse } from "next/server";
import fs from "fs/promises";
import path from "path";

export async function GET() {
  try {
    const statePath = path.join(process.cwd(), "public", "data", "cockpit_state.json");
    const eventsPath = path.join(process.cwd(), "public", "data", "events.json");

    const [stateRaw, eventsRaw] = await Promise.all([
      fs.readFile(statePath, "utf-8"),
      fs.readFile(eventsPath, "utf-8"),
    ]);

    return NextResponse.json({
      cockpit_state: JSON.parse(stateRaw),
      events: JSON.parse(eventsRaw),
    });
  } catch (error) {
    return NextResponse.json(
      { error: "Failed to read cockpit JSON contract", details: String(error) },
      { status: 500 }
    );
  }
}
