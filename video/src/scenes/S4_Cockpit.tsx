import React from "react";
import { useCurrentFrame } from "remotion";
import { C, MONO, easeOut } from "../theme";
import { GridBg, SceneTitle, LowerThird, Chip, Counter, PanelFrame, CurveChart, BarMeter, RegimeBadge, ProvisionalChip } from "../components/primitives";
import { curves, gateFlagsLive, usage, cockpit, competitionEquity, fmtUsd, provisional } from "../data/load";

export const S4_Cockpit: React.FC = () => {
  const frame = useCurrentFrame();
  const latest = curves[curves.length - 1];
  const pts = latest?.points ?? [];
  const sessionLabel = [...pts].reverse().find((p) => (p as any).label)?.label ?? (latest as any)?.label ?? "LIVE";
  const series = [
    { name: "VETO (executed)", color: C.blue, points: pts.map((p) => p.veto) },
    { name: "shadow (unfiltered)", color: C.sub, points: pts.map((p) => p.shadow), dash: true },
    { name: "SPY baseline", color: C.faint, points: pts.map((p) => p.baseline), dash: true },
  ];
  if (pts.some((p) => p.agent_veto != null)) {
    series.push({ name: "agent-veto counterfactual", color: C.gain, points: pts.map((p) => p.agent_veto), dash: true } as any);
  }
  const att = cockpit.attribution_live;
  const flagged = gateFlagsLive.filter((g) => g.flagged > 0);
  const xLabels = pts.length
    ? [pts[0].as_of_et.slice(11), pts[Math.floor(pts.length / 2)].as_of_et.slice(11), pts[pts.length - 1].as_of_et.slice(11)]
    : [];

  return (
    <GridBg>
      <SceneTitle kicker="THE COCKPIT · :3100" title="Everything measurable, in one place" style={{ position: "absolute", left: 96, top: 54 }} />
      {provisional ? <ProvisionalChip style={{ position: "absolute", right: 96, top: 78 }} /> : null}

      {/* KPI strip */}
      <div style={{ position: "absolute", left: 96, right: 96, top: 168, display: "flex", gap: 22, opacity: easeOut((frame - 10) / 20) }}>
        {[
          ["equity", <Counter key="e" to={competitionEquity} start={15} dur={50} format={(v) => fmtUsd(v)} style={{ fontSize: 34 }} />],
          ["posture", <RegimeBadge key="p" posture="FULL" delay={20} size={22} />],
          ["flatten", <span key="f" style={{ fontFamily: MONO, fontSize: 30 }}>15:50 ET</span>],
          ["orders cap", <span key="o" style={{ fontFamily: MONO, fontSize: 30 }}>200 / day</span>],
        ].map(([label, node], i) => (
          <div key={i} style={{ flex: 1, background: C.panel, border: `1px solid ${C.hairline}`, borderRadius: 3, padding: "14px 22px", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ fontSize: 21, color: C.dim }}>{label as string}</span>
            {node as React.ReactNode}
          </div>
        ))}
      </div>

      {/* curves */}
      <PanelFrame
        title={`Equity & counterfactuals · ${latest?.date ?? ""}`}
        right={<Chip text={String(sessionLabel)} color={C.dim} style={{ fontSize: 15 }} />}
        delay={40}
        style={{ position: "absolute", left: 96, top: 268, width: 1030, height: 500 }}
      >
        <div style={{ padding: "10px 24px", width: 940, margin: "0 auto" }}>
          <CurveChart series={series} xLabels={xLabels} delay={60} drawDur={90} yFormat={(v) => (v < 0 ? "−$" : "$") + Math.abs(Math.round(v)).toLocaleString("en-US")} />
        </div>
      </PanelFrame>

      {/* attribution */}
      <PanelFrame title="Attribution · what the gate removed" delay={460} style={{ position: "absolute", left: 96, top: 772, width: 1030, height: 200 }}>
        <div style={{ display: "flex", gap: 50, padding: "20px 28px", alignItems: "center" }}>
          <div>
            <div style={{ fontFamily: MONO, fontSize: 32, color: C.blue }}>{fmtUsd(att?.veto?.pnl ?? 0, 2)}</div>
            <div style={{ fontSize: 19, color: C.dim }}>VETO book · n {att?.veto?.n ?? 0}</div>
          </div>
          <div>
            <div style={{ fontFamily: MONO, fontSize: 32, color: C.loss }}>{fmtUsd(att?.shadow?.pnl ?? 0, 2)}</div>
            <div style={{ fontSize: 19, color: C.dim }}>shadow · n {att?.shadow?.n ?? 0} · R {(att?.shadow?.r ?? 0).toFixed(2)}</div>
          </div>
          <div style={{ fontSize: 23, color: C.sub, maxWidth: 460, lineHeight: 1.5 }}>
            Same session, same proposals — the gate kept the executed book flat while unfiltered ideas lost.
          </div>
        </div>
      </PanelFrame>

      {/* gate-by-rule */}
      <PanelFrame title="Gate-by-rule · live flags" delay={200} style={{ position: "absolute", left: 1150, top: 268, width: 674, height: 300 }}>
        <div style={{ padding: "14px 24px", display: "flex", flexDirection: "column", gap: 10 }}>
          {flagged.map((g, i) => (
            <div key={g.id} style={{ display: "flex", alignItems: "center", gap: 16, opacity: easeOut((frame - 220 - i * 10) / 16) }}>
              <span style={{ fontFamily: MONO, fontSize: 23, color: C.blue, width: 56 }}>{g.id}</span>
              <div style={{ flex: 1, height: 10, background: C.bg, border: `1px solid ${C.hairline}`, borderRadius: 3 }}>
                <div style={{ height: "100%", width: `${easeOut((frame - 220 - i * 10) / 30) * (g.flagged / 4) * 100}%`, background: C.blueDeep }} />
              </div>
              <span style={{ fontFamily: MONO, fontSize: 23, width: 40, textAlign: "right" }}>{g.flagged}</span>
            </div>
          ))}
        </div>
      </PanelFrame>

      {/* cloud usage */}
      <PanelFrame title="Qoder Cloud usage · measured" delay={330} style={{ position: "absolute", left: 1150, top: 592, width: 674, height: 380 }}>
        <div style={{ padding: "18px 26px" }}>
          <div style={{ display: "flex", gap: 40, marginBottom: 20 }}>
            <div>
              <Counter to={usage.totals.credits} start={350} dur={50} format={(v) => v.toFixed(1)} style={{ fontSize: 42, color: C.blue }} />
              <div style={{ fontSize: 19, color: C.dim }}>credits</div>
            </div>
            <div>
              <Counter to={usage.totals.runs} start={360} dur={50} style={{ fontSize: 42 }} />
              <div style={{ fontSize: 19, color: C.dim }}>runs</div>
            </div>
          </div>
          {usage.by_model.slice(0, 3).map((m, i) => (
            <BarMeter key={m.model} label={m.model} value={m.credits} max={usage.totals.credits} display={m.credits.toFixed(1)} delay={380 + i * 12} />
          ))}
        </div>
      </PanelFrame>

      <LowerThird from={40} to={195} text="Executed equity against the market — and against our own counterfactuals." sub="Session marks shown with their real source label." />
      <LowerThird from={205} to={325} text="Every gate flag, by rule, from the postmortem scorecard." />
      <LowerThird from={335} to={455} text="Exactly what the cloud agents cost — credits by model, measured per run." />
      <LowerThird from={465} to={715} text="The shadow book prices what the gate removed. Honesty is a panel, not a footnote." />
    </GridBg>
  );
};