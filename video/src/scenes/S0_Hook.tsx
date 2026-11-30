import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, Easing } from "remotion";
import { C, FONT, MONO, easeOut } from "../theme";
import { GridBg, Chip, Counter } from "../components/primitives";
import { equityHistory, competitionEquity, provisional, fmtUsd } from "../data/load";

export const S0_Hook: React.FC = () => {
  const frame = useCurrentFrame();
  const draw = easeOut(frame / 90);
  const titleO = easeOut((frame - 60) / 30);
  const subO = easeOut((frame - 95) / 30);
  const tagO = easeOut((frame - 140) / 30);

  const w = 1100;
  const h = 260;
  const n = equityHistory.length;
  const pts = equityHistory
    .map((p, i) => `${60 + (i / Math.max(1, n - 1)) * (w - 120)},${h / 2}`)
    .slice(0, Math.max(2, Math.ceil(n * draw)))
    .join(" ");

  return (
    <GridBg>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
        <div style={{ opacity: Math.min(1, frame / 20), marginBottom: 30 }}>
          <svg width={w} height={h} style={{ display: "block" }}>
            <line x1={60} x2={w - 60} y1={h / 2} y2={h / 2} stroke={C.grid} strokeWidth={1} />
            <polyline points={pts} fill="none" stroke={C.blue} strokeWidth={3} />
            <text x={w - 56} y={h / 2 - 16} fill={C.faint} fontSize={18} fontFamily={MONO} textAnchor="end">
              competition equity · live
            </text>
          </svg>
          <div style={{ textAlign: "center", marginTop: -20 }}>
            <Counter
              to={competitionEquity}
              start={20}
              dur={70}
              format={(v) => fmtUsd(v)}
              style={{ fontSize: 44, color: C.sub }}
            />
            {provisional ? <Chip text="PROVISIONAL" color={C.dim} style={{ marginLeft: 18, fontSize: 16 }} /> : null}
          </div>
        </div>
        <div
          style={{
            fontSize: 120,
            fontWeight: 700,
            letterSpacing: 8,
            opacity: titleO,
            transform: `translateY(${(1 - titleO) * 30}px)`,
          }}
        >
          VETO
        </div>
        <div style={{ fontSize: 38, color: C.sub, opacity: subO, marginTop: 8, fontWeight: 500 }}>
          a defensible AI trading desk
        </div>
        <div style={{ fontSize: 26, color: C.dim, opacity: subO, marginTop: 18, fontFamily: MONO }}>
          Moomoo x Qoder AI Paper Trading Agent Challenge
        </div>
        <div
          style={{
            fontSize: 30,
            color: C.blue,
            opacity: tagO,
            marginTop: 44,
            fontFamily: MONO,
            letterSpacing: 2,
          }}
        >
          Not reckless. Defensible.
        </div>
      </AbsoluteFill>
    </GridBg>
  );
};