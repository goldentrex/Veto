import React from "react";
import { useCurrentFrame } from "remotion";
import { C, MONO, easeOut } from "../theme";
import { GridBg, SceneTitle, LowerThird, Chip, Counter, PanelFrame, ProvisionalChip } from "../components/primitives";
import { equityHistory, competitionEquity, competitionFills, START_EQUITY, fmtUsd, fmtPct, distinctTickers, roundTrips, submissionStatus } from "../data/load";

export const S6_Results: React.FC = () => {
  const frame = useCurrentFrame();
  const ret = ((competitionEquity - START_EQUITY) / START_EQUITY) * 100;
  let peak = -Infinity;
  let maxDD = 0;
  for (const p of equityHistory) {
    peak = Math.max(peak, p.equity);
    maxDD = Math.min(maxDD, ((p.equity - peak) / peak) * 100);
  }

  const cards = [
    { label: "equity", node: <Counter to={competitionEquity} start={20} dur={60} format={(v) => fmtUsd(v)} style={{ fontSize: 58, color: C.blue }} /> },
    { label: "net return", node: <Counter to={ret} start={35} dur={60} format={(v) => fmtPct(v)} style={{ fontSize: 58, color: ret >= 0 ? C.gain : C.loss }} /> },
    { label: "max drawdown", node: <Counter to={maxDD} start={50} dur={60} format={(v) => v.toFixed(2) + "%"} style={{ fontSize: 58 }} /> },
    { label: "filled orders", node: <Counter to={competitionFills} start={65} dur={50} style={{ fontSize: 58 }} /> },
  ];

  return (
    <GridBg>
      <SceneTitle kicker="RESULTS · HONESTLY" title="A short sample, stated as one" style={{ position: "absolute", left: 96, top: 64 }} />
      {submissionStatus === "window_open" ? <ProvisionalChip style={{ position: "absolute", right: 96, top: 84 }} /> : null}

      <div style={{ position: "absolute", left: 96, right: 96, top: 220, display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 24 }}>
        {cards.map((c, i) => (
          <PanelFrame key={c.label} delay={10 + i * 10} style={{ height: 180 }}>
            <div style={{ padding: "24px 28px" }}>
              {c.node}
              <div style={{ fontSize: 22, color: C.dim, marginTop: 8 }}>{c.label}</div>
            </div>
          </PanelFrame>
        ))}
      </div>

      <div style={{ position: "absolute", left: 96, top: 430, display: "flex", gap: 16, opacity: easeOut((frame - 90) / 20) }}>
        <Chip text={`LIVE SAMPLE · ${distinctTickers.length} TICKERS · ${roundTrips} ROUND TRIPS`} color={C.dim} />
        <Chip text="THREE-TICKER REQUIREMENT NOT MET" color={C.loss} />
        <Chip text={submissionStatus === "final_verified" ? "POST-CLOSE VERIFIED" : submissionStatus === "closed_window_unverified" ? "WINDOW CLOSED · POST-CLOSE UNVERIFIED" : "PROVISIONAL · WINDOW OPEN"} color={C.faint} />
      </div>

      <div style={{ position: "absolute", left: 96, right: 96, top: 530, display: "flex", flexDirection: "column", gap: 22 }}>
        {[
          ["WORKED", "Pre-registered gates held the desk flat through the day-1 reconcile hold — zero forced trades.", C.gain],
          ["FAILED", "Sleeve B: negative OOS (t −4.91). Sleeve F: zero OOS trades. Both disabled, not tuned.", C.loss],
          ["FIXED", "Day-1 hold scoped to identity mismatches only (commit 8f7f59a) — approved entries unblocked.", C.blue],
        ].map(([k, v, col], i) => (
          <div key={k as string} style={{ display: "flex", gap: 26, alignItems: "baseline", opacity: easeOut((frame - 120 - i * 25) / 20) }}>
            <span style={{ fontFamily: MONO, fontSize: 24, color: col as string, width: 130 }}>{k}</span>
            <span style={{ fontSize: 27, color: C.sub, lineHeight: 1.5 }}>{v}</span>
          </div>
        ))}
      </div>

      <LowerThird from={20} to={115} text="Real account equity, real drawdown, real filled-order count — nothing annualized, nothing promised." />
      <LowerThird from={125} to={355} text="Two filled tickers, not three. The limitation is disclosed; no trades were manufactured to hide it." />
    </GridBg>
  );
};