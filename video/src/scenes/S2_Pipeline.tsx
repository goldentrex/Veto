import React from "react";
import { useCurrentFrame } from "remotion";
import { C, MONO, easeOut } from "../theme";
import { GridBg, SceneTitle, LowerThird, Chip, Counter, RegimeBadge, GateStamp, PanelFrame } from "../components/primitives";
import { universe, sleeves, GATES, gateFlagsLive, totalGateFlagsLive, liveHolds, liveVetoes, policy, account, firstVeto, competitionFills, competitionOrdersToday } from "../data/load";

const STAGES = ["Universe", "Regime", "Sleeves", "Gates R1–R20", "Committee", "Order", "Exits", "Postmortem"];
const BEATS = [0, 110, 230, 350, 620, 710, 790, 850, 900];

const beatIndex = (f: number) => {
  for (let i = BEATS.length - 2; i >= 0; i--) if (f >= BEATS[i]) return i;
  return 0;
};
const beatOpacity = (f: number, i: number) => {
  const a = BEATS[i];
  const b = BEATS[i + 1];
  return Math.min(easeOut((f - a) / 14), easeOut((b - f) / 10));
};

const Stage: React.FC<{ i: number; children: React.ReactNode }> = ({ i, children }) => {
  const frame = useCurrentFrame();
  const o = beatOpacity(frame, i);
  if (o <= 0.01) return null;
  return (
    <div style={{ position: "absolute", left: 96, right: 96, top: 300, bottom: 140, opacity: o }}>
      {children}
    </div>
  );
};

export const S2_Pipeline: React.FC = () => {
  const frame = useCurrentFrame();
  const bi = beatIndex(frame);
  const stripY = 195;
  const nodeW = 205;
  const gap = 12;
  const xOf = (i: number) => 96 + i * (nodeW + gap);
  const particleT = easeOut((frame - BEATS[bi]) / 25);
  const px = xOf(bi) + nodeW / 2 + (bi > 0 ? 0 : 0);

  return (
    <GridBg>
      <SceneTitle kicker="THE MECHANISM" title="Every idea earns its size" delay={0} style={{ position: "absolute", left: 96, top: 54 }} />
      <Chip text="MECHANISM WALKTHROUGH · COUNTERS ARE LIVE DATA" color={C.dim} style={{ position: "absolute", right: 96, top: 78, fontSize: 15 }} />

      {/* pipeline strip */}
      {STAGES.map((s, i) => (
        <div
          key={i}
          style={{
            position: "absolute",
            left: xOf(i),
            top: stripY,
            width: nodeW,
            height: 58,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            background: i === bi ? `${C.blueDeep}22` : C.panel,
            border: `1px solid ${i === bi ? C.blue : C.hairline}`,
            borderRadius: 3,
            fontSize: 21,
            fontWeight: i === bi ? 600 : 500,
            color: i === bi ? C.blue : i < bi ? C.sub : C.faint,
            opacity: easeOut((frame - i * 4) / 15),
          }}
        >
          {s}
        </div>
      ))}
      <div
        style={{
          position: "absolute",
          left: px - 6,
          top: stripY - 16,
          width: 12,
          height: 12,
          borderRadius: 6,
          background: C.blue,
          boxShadow: `0 0 16px ${C.blue}`,
          opacity: 0.9,
        }}
      />

      {/* b0 · Universe */}
      <Stage i={0}>
        <div style={{ display: "flex", gap: 80, alignItems: "center", height: "100%" }}>
          <div>
            <Counter to={universe.orb_wide} start={BEATS[0] + 8} dur={50} style={{ fontSize: 150, color: C.blue }} />
            <div style={{ fontSize: 30, color: C.sub, marginTop: 4 }}>large-caps screened for sleeve A</div>
            <div style={{ display: "flex", gap: 14, marginTop: 26, flexWrap: "wrap" }}>
              <Chip text={`${universe.leaders} LEADERS`} />
              <Chip text={`${universe.etfs} ETFs`} />
              <Chip text={`${universe.etf_rs} ETF-RS`} />
              <Chip text="ANT · IPO PROBATION" color={C.dim} />
            </div>
            <div style={{ fontSize: 22, color: C.dim, marginTop: 22, fontFamily: MONO }}>
              gate re-checks $1 price / $500M cap on every order
            </div>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(16, 22px)", gap: 8 }}>
            {Array.from({ length: universe.orb_wide }).map((_, i) => (
              <div
                key={i}
                style={{
                  width: 12,
                  height: 12,
                  borderRadius: 6,
                  background: C.blueDeep,
                  opacity: 0.25 + 0.6 * easeOut((frame - BEATS[0] - 10 - i * 0.4) / 20),
                }}
              />
            ))}
          </div>
        </div>
      </Stage>

      {/* b1 · Regime */}
      <Stage i={1}>
        <div style={{ display: "flex", flexDirection: "column", gap: 34, justifyContent: "center", height: "100%" }}>
          <div style={{ display: "flex", gap: 26, alignItems: "center" }}>
            {["FULL", "CAUTIOUS", "DEFENSE", "LOCKDOWN"].map((p, i) => (
              <div key={p} style={{ opacity: p === "FULL" ? 1 : 0.45 }}>
                <RegimeBadge posture={p} delay={BEATS[1] + 6 + i * 8} size={28} />
              </div>
            ))}
            <Chip text="v1.6 OVERLAY · force FULL · breakers intact" color={C.blue} style={{ marginLeft: 20 }} />
          </div>
          <div style={{ fontSize: 26, color: C.sub, fontFamily: MONO }}>
            inputs: QQQ vs EMA10/20 · market breadth · VIX
          </div>
          <PanelFrame title="Circuit breakers — always armed" delay={BEATS[1] + 30} style={{ width: 1100 }}>
            <div style={{ padding: "20px 24px", fontSize: 25, color: C.sub, lineHeight: 1.8, fontFamily: MONO }}>
              daily-loss stop · VIX &gt; 30 · VIX day-change ≥ 25% · missing data → fail-closed
            </div>
          </PanelFrame>
        </div>
      </Stage>

      {/* b2 · Sleeves */}
      <Stage i={2}>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 24, alignContent: "center", height: "100%" }}>
          {sleeves.map((s, i) => (
            <div
              key={s.key}
              style={{
                background: C.panel,
                border: `1px solid ${s.weight === 0 ? C.hairline : C.blueDeep}`,
                borderRadius: 3,
                padding: "22px 26px",
                opacity: (s.weight === 0 ? 0.5 : 1) * easeOut((frame - BEATS[2] - i * 8) / 18),
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                <span style={{ fontSize: 40, fontWeight: 700, color: s.weight === 0 ? C.faint : C.blue }}>{s.key}</span>
                <span style={{ fontFamily: MONO, fontSize: 34, color: s.weight === 0 ? C.faint : C.text }}>
                  ×{s.weight.toFixed(1)}
                </span>
              </div>
              <div style={{ fontSize: 22, color: C.sub, marginTop: 8, minHeight: 60 }}>{s.name}</div>
              <div style={{ fontSize: 19, color: s.weight === 0 ? C.loss : C.dim, fontFamily: MONO, marginTop: 8 }}>{s.note}</div>
            </div>
          ))}
        </div>
      </Stage>

      {/* b3 · Gate funnel — the money shot */}
      <Stage i={3}>
        <GateFunnel />
      </Stage>

      {/* b4 · Committee */}
      <Stage i={4}>
        <div style={{ display: "flex", gap: 70, alignItems: "center", height: "100%" }}>
          <PanelFrame title={`Real decision · ${firstVeto?.date ?? ""} ${firstVeto?.phase ?? ""}`} delay={BEATS[4]} style={{ width: 760 }}>
            <div style={{ padding: "26px 30px", fontFamily: MONO, fontSize: 28, lineHeight: 2 }}>
              <div>
                {firstVeto?.symbol ?? "—"} · {firstVeto?.side ?? ""} {firstVeto?.qty ?? ""} · sleeve {firstVeto?.sleeve ?? "—"}
              </div>
              <div style={{ color: C.dim, fontSize: 23 }}>proposal {firstVeto?.proposal_id ?? ""} · gate + committee review</div>
              <div style={{ display: "flex", gap: 12, marginTop: 14 }}>
                {(firstVeto?.rule_ids ?? []).map((r) => (
                  <Chip key={r} text={r} color={C.loss} />
                ))}
              </div>
            </div>
            <GateStamp text="VETO" at={BEATS[4] + 35} color={C.blue} style={{ right: 40, top: 60 }} />
          </PanelFrame>
          <div style={{ maxWidth: 700 }}>
            <div style={{ fontSize: 42, fontWeight: 600, lineHeight: 1.35 }}>
              Judgment may only <span style={{ color: C.blue }}>veto</span> or{" "}
              <span style={{ color: C.blue }}>downsize</span>.
            </div>
            <div style={{ fontSize: 28, color: C.dim, marginTop: 18 }}>Never upsize. Deterministic code has the final word.</div>
          </div>
        </div>
      </Stage>

      {/* b5 · Order */}
      <Stage i={5}>
        <div style={{ display: "flex", gap: 80, alignItems: "center", height: "100%" }}>
          <div>
            <div style={{ fontSize: 40, fontWeight: 600, lineHeight: 1.4 }}>
              Stage-2 autopilot: gate-clean orders auto-submit.
              <br />
              <span style={{ color: C.dim }}>Exceptions notify a human.</span>
            </div>
            <div style={{ display: "flex", gap: 60, marginTop: 44 }}>
              <div>
                <Counter to={competitionOrdersToday} start={BEATS[5] + 10} style={{ fontSize: 80, color: C.blue }} />
                <div style={{ fontSize: 23, color: C.dim }}>orders today</div>
              </div>
              <div>
                <Counter to={competitionFills} start={BEATS[5] + 10} style={{ fontSize: 80, color: C.blue }} />
                <div style={{ fontSize: 23, color: C.dim }}>fills to date</div>
              </div>
            </div>
          </div>
          <div style={{ fontSize: 30, color: C.sub, maxWidth: 560, lineHeight: 1.6, borderLeft: `3px solid ${C.blue}`, paddingLeft: 28 }}>
            Participation is earned, not forced. A quiet day at zero is a valid outcome.
          </div>
        </div>
      </Stage>

      {/* b6 · Exits */}
      <Stage i={6}>
        <div style={{ display: "flex", flexDirection: "column", gap: 26, justifyContent: "center", height: "100%" }}>
          {[
            ["intraday", "flat by 15:50 ET — never hold overnight"],
            ["swing", "flat by Nov 25, 15:45 ET"],
            ["half-day", "Nov 27 · flat by 12:45 ET"],
            ["stops", "soft stops polled every 5 minutes"],
          ].map(([k, v], i) => (
            <div key={k} style={{ display: "flex", gap: 26, alignItems: "center", opacity: easeOut((frame - BEATS[6] - i * 8) / 16) }}>
              <Chip text={k.toUpperCase()} style={{ width: 160, textAlign: "center" }} />
              <span style={{ fontSize: 30, color: C.sub, fontFamily: MONO }}>{v}</span>
            </div>
          ))}
        </div>
      </Stage>

      {/* b7 · Postmortem */}
      <Stage i={7}>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 24, alignContent: "center", height: "100%" }}>
          {["scorecards", "lessons", "shadow book", "agent-veto counterfactual"].map((t, i) => (
            <PanelFrame key={t} title={t} delay={BEATS[7] + i * 6} style={{ height: 220 }}>
              <div style={{ padding: 20, fontSize: 21, color: C.dim, lineHeight: 1.6 }}>
                {i === 0
                  ? "per-role mean R / win rate, gate-by-rule flags"
                  : i === 1
                    ? "written lessons, rebuilt from the ledger"
                    : i === 2
                      ? "every unfiltered proposal, marked honestly"
                      : "what the gate removed, priced in R"}
              </div>
            </PanelFrame>
          ))}
        </div>
      </Stage>

      <LowerThird from={6} to={105} text="172 large-caps plus leaders and ETFs — every name re-checked per order." />
      <LowerThird from={115} to={225} text="The regime sets posture. Competition overlay runs FULL — the four kill switches stay armed." />
      <LowerThird from={235} to={345} text="Four sleeves earn size. B and F sit at zero — disabled by evidence, not by taste." />
      <LowerThird from={355} to={615} text="Twenty gates stand between an idea and an order." sub="Counters show real live-session flags from the scorecard." />
      <LowerThird from={625} to={705} text="A real proposal, vetoed: stale evidence and account checks bind before judgment." />
      <LowerThird from={715} to={785} text="Only gate-clean orders reach the broker. Zero forced trades." />
      <LowerThird from={795} to={845} text="Intraday names never hold overnight. The calendar is a risk control." />
      <LowerThird from={855} to={895} text="Every session ends in a postmortem — including the counterfactuals." />
    </GridBg>
  );
};

const GateFunnel: React.FC = () => {
  const frame = useCurrentFrame();
  const local = frame - BEATS[3];
  const cols = [GATES.slice(0, 10), GATES.slice(10)];
  const flags = Object.fromEntries(gateFlagsLive.map((g) => [g.id, g.flagged]));
  // proposal dots stream across the top; flagged gates pulse as dots pass
  const dots = Array.from({ length: 9 }).map((_, i) => {
    const t = ((local * 2.2 + i * 190) % 1720) / 1720;
    return { x: 40 + t * 1640, o: Math.min(1, t * 10, (1 - t) * 10) };
  });
  return (
    <div style={{ height: "100%", display: "flex", flexDirection: "column" }}>
      <div style={{ position: "relative", height: 46, marginBottom: 10 }}>
        <div style={{ position: "absolute", left: 0, right: 0, top: 22, height: 1, background: C.hairline }} />
        {dots.map((d, i) => (
          <div key={i} style={{ position: "absolute", left: d.x, top: 16, width: 11, height: 11, borderRadius: 6, background: C.blue, opacity: d.o * 0.9 }} />
        ))}
        <span style={{ position: "absolute", right: 0, top: -8, fontFamily: MONO, fontSize: 18, color: C.faint }}>proposals →</span>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "6px 40px", flex: 1 }}>
        {cols.map((col, ci) => (
          <div key={ci} style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {col.map((g, ri) => {
              const n = flags[g.id] ?? 0;
              const pulse = n > 0 ? 0.5 + 0.5 * Math.sin((local - ri * 7) / 9) : 0;
              return (
                <div
                  key={g.id}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 14,
                    background: C.panel,
                    border: `1px solid ${n > 0 ? `rgba(96,165,250,${0.35 + 0.4 * pulse})` : C.hairline}`,
                    borderRadius: 3,
                    padding: "5px 14px",
                    opacity: easeOut((local - (ci * 10 + ri) * 2) / 14),
                    height: 42,
                  }}
                >
                  <span style={{ fontFamily: MONO, fontSize: 21, color: n > 0 ? C.blue : C.dim, width: 52 }}>{g.id}</span>
                  <span style={{ fontSize: 20, color: C.sub, flex: 1 }}>{g.label}</span>
                  <span style={{ fontFamily: MONO, fontSize: 17, color: C.faint }}>{g.action}</span>
                  {n > 0 ? (
                    <span style={{ fontFamily: MONO, fontSize: 20, color: C.blue, width: 96, textAlign: "right", whiteSpace: "nowrap" }}>
                      {n} flag{n > 1 ? "s" : ""}
                    </span>
                  ) : (
                    <span style={{ width: 96 }} />
                  )}
                </div>
              );
            })}
          </div>
        ))}
      </div>
      <div style={{ display: "flex", gap: 50, marginTop: 16, alignItems: "baseline" }}>
        <span style={{ fontSize: 24, color: C.dim }}>live sessions to date:</span>
        <span style={{ fontFamily: MONO, fontSize: 30, color: C.blue }}>
          <Counter to={totalGateFlagsLive} start={BEATS[3] + 40} dur={40} /> gate flags
        </span>
        <span style={{ fontFamily: MONO, fontSize: 30, color: C.sub }}>
          <Counter to={liveHolds} start={BEATS[3] + 55} dur={35} /> HOLD
        </span>
        <span style={{ fontFamily: MONO, fontSize: 30, color: C.sub }}>
          <Counter to={liveVetoes} start={BEATS[3] + 65} dur={35} /> VETO
        </span>
      </div>
    </div>
  );
};