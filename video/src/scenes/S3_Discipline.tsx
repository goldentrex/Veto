import React from "react";
import { useCurrentFrame } from "remotion";
import { C, MONO, easeOut } from "../theme";
import { GridBg, SceneTitle, LowerThird, Chip, GateStamp } from "../components/primitives";
import { backtest } from "../data/load";

const ADDENDA = [
  { k: "K1", hash: "3c44000", title: "Sleeve E — ETF relative-strength core", outcome: "weight 1.0 · OOS 421 weeks" },
  { k: "K2", hash: "0ffe2b3", title: "Sleeve A — wide universe", outcome: "weight 0.5 · t 0.854" },
  { k: "K3", hash: "1b186f2", title: "RVOL universe expansion 101 → 172", outcome: "gates unchanged" },
  { k: "K4", hash: "9edd5e5", title: "Sleeve F — VWAP mean reversion", outcome: "tested once · rejected" },
];

const FORMULA = "exp > 0 & t ≥ 1 → 1.0    exp > 0 & t < 1 → 0.5    else → 0";

export const S3_Discipline: React.FC = () => {
  const frame = useCurrentFrame();
  const fOos = backtest.sleeve_f?.results?.segments?.oos;
  const fN = fOos?.shadow?.n ?? 0;
  const fSessions = fOos?.sessions ?? 0;
  const typed = FORMULA.slice(0, Math.floor(Math.max(0, frame - 190) * 1.4));
  return (
    <GridBg>
      <SceneTitle kicker="PRE-REGISTRATION" title="Changes committed before results" style={{ position: "absolute", left: 96, top: 64 }} />

      {/* git line */}
      <div style={{ position: "absolute", left: 96, right: 96, top: 300, height: 2, background: C.hairline, opacity: easeOut(frame / 25) }} />
      <div style={{ position: "absolute", left: 96, right: 96, top: 240, display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 28 }}>
        {ADDENDA.map((a, i) => {
          const o = easeOut((frame - 20 - i * 22) / 20);
          return (
            <div key={a.k} style={{ opacity: o, transform: `translateY(${(1 - o) * 20}px)` }}>
              <div style={{ width: 14, height: 14, borderRadius: 7, background: C.blue, margin: "52px auto 18px", boxShadow: `0 0 12px ${C.blueDeep}` }} />
              <div style={{ background: C.panel, border: `1px solid ${C.hairline}`, borderRadius: 3, padding: "18px 20px", minHeight: 190 }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontFamily: MONO }}>
                  <span style={{ color: C.blue, fontSize: 26, fontWeight: 700 }}>{a.k}</span>
                  <span style={{ color: C.faint, fontSize: 20 }}>{a.hash}</span>
                </div>
                <div style={{ fontSize: 22, color: C.text, marginTop: 10, lineHeight: 1.4 }}>{a.title}</div>
                <div style={{ fontSize: 19, color: C.dim, fontFamily: MONO, marginTop: 12 }}>{a.outcome}</div>
              </div>
            </div>
          );
        })}
      </div>

      {/* weight rule */}
      <div style={{ position: "absolute", left: 96, top: 560, opacity: easeOut((frame - 180) / 20) }}>
        <div style={{ fontSize: 24, color: C.dim, marginBottom: 12 }}>weight set by a fixed rule — no post-hoc tuning</div>
        <div style={{ fontFamily: MONO, fontSize: 32, color: C.blue, minHeight: 44 }}>{typed}</div>
      </div>

      {/* F rejection */}
      <div style={{ position: "absolute", left: 96, right: 96, top: 700, display: "flex", gap: 40, alignItems: "center", opacity: easeOut((frame - 280) / 20) }}>
        <div style={{ background: C.panel, border: `1px solid ${C.hairline}`, borderRadius: 3, padding: "22px 30px", position: "relative", width: 720 }}>
          <div style={{ fontSize: 28, fontWeight: 600 }}>Sleeve F · VWAP mean reversion</div>
          <div style={{ fontFamily: MONO, fontSize: 23, color: C.dim, marginTop: 10 }}>
            {fSessions} OOS sessions · {fN} trades · arm_f = {String(backtest.sleeve_f?.decision?.arm_f)}
          </div>
          <GateStamp text="REJECTED" at={310} color={C.blue} style={{ right: 24, top: -22, fontSize: 28 }} />
        </div>
        <div style={{ fontSize: 28, color: C.sub, maxWidth: 800, lineHeight: 1.5 }}>
          No out-of-sample edge → weight zero. We disabled it.
          <br />
          <span style={{ color: C.dim }}>We didn't tune it into existence.</span>
        </div>
      </div>

      <LowerThird from={20} to={175} text="Every parameter change is an addendum, committed before its single backtest run." sub="K1–K4 · real commit hashes shown." />
      <LowerThird from={185} to={275} text="A fixed formula turns evidence into weight. Nothing is tuned after seeing numbers." />
      <LowerThird from={285} to={415} text="When a sleeve had no out-of-sample edge, we rejected it — and documented why." />
    </GridBg>
  );
};