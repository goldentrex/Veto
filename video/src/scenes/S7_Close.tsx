import React from "react";
import { useCurrentFrame, spring, useVideoConfig } from "remotion";
import { C, MONO, easeOut } from "../theme";
import { GridBg, Chip } from "../components/primitives";

const SKILLS = [
  "veto-signal-engine",
  "veto-risk-gate",
  "veto-order-guard",
  "veto-regime-radar",
  "veto-post-mortem",
  "veto-red-team-checklist",
];

export const S7_Close: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const boxS = spring({ frame: frame - 60, fps, config: { damping: 16 } });
  const titleO = easeOut((frame - 100) / 25);
  return (
    <GridBg>
      <div style={{ position: "absolute", left: 96, top: 120, width: 1200 }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 16 }}>
          {SKILLS.map((s, i) => (
            <div
              key={s}
              style={{
                opacity: easeOut((frame - i * 5) / 15),
                background: C.panel,
                border: `1px solid ${C.hairline}`,
                borderRadius: 3,
                padding: "12px 20px",
                fontFamily: MONO,
                fontSize: 22,
                color: C.sub,
              }}
            >
              {s}.zip
            </div>
          ))}
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 16, marginTop: 22 }}>
          {["scripts/cycle.py", "scripts/qca_release.py", "addenda K1–K4", "runbooks + tests"].map((s, i) => (
            <div
              key={s}
              style={{
                opacity: easeOut((frame - 20 - i * 5) / 15),
                background: C.panel,
                border: `1px solid ${C.hairline}`,
                borderRadius: 3,
                padding: "12px 20px",
                fontFamily: MONO,
                fontSize: 22,
                color: C.dim,
              }}
            >
              {s}
            </div>
          ))}
        </div>
      </div>

      <div
        style={{
          position: "absolute",
          right: 140,
          top: 160,
          width: 420,
          height: 260,
          opacity: boxS,
          transform: `scale(${0.9 + 0.1 * boxS})`,
          border: `2px solid ${C.blue}`,
          borderRadius: 3,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          gap: 14,
          boxShadow: `0 0 40px ${C.blueDeep}33`,
        }}
      >
        <div style={{ fontSize: 30, fontWeight: 600 }}>runnable package</div>
        <div style={{ fontFamily: MONO, fontSize: 20, color: C.dim }}>skills · scripts · evidence</div>
        <Chip text="ONE-COMMAND RELEASE" color={C.blue} />
      </div>

      <div style={{ position: "absolute", left: 0, right: 0, top: 560, textAlign: "center", opacity: titleO, transform: `translateY(${(1 - titleO) * 24}px)` }}>
        <div style={{ fontSize: 96, fontWeight: 700, letterSpacing: 6 }}>VETO</div>
        <div style={{ fontSize: 32, color: C.sub, marginTop: 10 }}>a defensible AI trading desk · built on Qoder</div>
        <div style={{ fontFamily: MONO, fontSize: 24, color: C.dim, marginTop: 26 }}>
          Moomoo x Qoder AI Paper Trading Agent Challenge · account 5830147 · paper only
        </div>
      </div>
    </GridBg>
  );
};