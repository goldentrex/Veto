export const SERIES = [
  { key: "veto", name: "VETO book (real fills)", short: "VETO", color: "#047857" },
  { key: "agent_veto", name: "Agent-vetoed ORB opportunities (hypothetical)", short: "No veto", color: "#0284c7" },
  { key: "shadow", name: "Shadow book (unfiltered, modelled exits)", short: "Shadow", color: "#7c3aed" },
  { key: "baseline", name: "SPY buy-and-hold", short: "SPY", color: "#64748b" },
] as const;

export const SERIES_HELP: Record<string, string> = {
  veto: "The VETO strategy book: REAL 1-share fills on the practice rehearsal account, marked to market with modelled fees. The only book with real broker fills — and they are rehearsal, not contest.",
  agent_veto: "Hypothetical ORB opportunities that the AI gate vetoed but which passed the original risk gates. Shows what you would have made without VETO. Modelled stops/exits, no fees; not an executable portfolio.",
  shadow: "The unfiltered proposal book: every candidate trade without the gate, with modelled exits. A modelled counterfactual, not real orders.",
  baseline: "SPY buy-and-hold of the same notional over the same window — the passive market benchmark. Modelled, no broker order.",
};

// attribution.CAPITAL: every book starts at $100k, so % = pnl / 1000.
export const START_CAPITAL = 100_000;
export const toPct = (v: number) => (v / START_CAPITAL) * 100;