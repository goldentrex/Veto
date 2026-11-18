export const SERIES = [
  { key: "veto", name: "VETO book (real fills)", short: "VETO", color: "#047857" },
  { key: "agent_veto", name: "Agent-vetoed ORB opportunities (hypothetical)", short: "No veto", color: "#0284c7" },
  { key: "shadow", name: "Shadow book (unfiltered, modelled exits)", short: "Shadow", color: "#7c3aed" },
  { key: "baseline", name: "SPY buy-and-hold", short: "SPY", color: "#64748b" },
] as const;

// attribution.CAPITAL: every book starts at $100k, so % = pnl / 1000.
export const START_CAPITAL = 100_000;
export const toPct = (v: number) => (v / START_CAPITAL) * 100;