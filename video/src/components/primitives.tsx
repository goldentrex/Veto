import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig, Easing } from "remotion";
import { C, FONT, MONO, easeOut } from "../theme";

export const GridBg: React.FC<{ children?: React.ReactNode }> = ({ children }) => (
  <div
    style={{
      width: "100%",
      height: "100%",
      background: `radial-gradient(1200px 800px at 50% 38%, ${C.bg2} 0%, ${C.bg} 70%)`,
      position: "relative",
      overflow: "hidden",
      fontFamily: FONT,
      color: C.text,
    }}
  >
    <svg width="100%" height="100%" style={{ position: "absolute", inset: 0, opacity: 0.06 }}>
      <defs>
        <pattern id="grid" width="48" height="48" patternUnits="userSpaceOnUse">
          <path d="M 48 0 L 0 0 0 48" fill="none" stroke={C.grid} strokeWidth="1" />
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill="url(#grid)" />
    </svg>
    <div style={{ position: "absolute", inset: 0 }}>{children}</div>
  </div>
);

export const PanelFrame: React.FC<{
  title?: string;
  right?: React.ReactNode;
  children: React.ReactNode;
  style?: React.CSSProperties;
  delay?: number;
}> = ({ title, right, children, style, delay = 0 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: frame - delay, fps, config: { damping: 16, mass: 0.8 } });
  return (
    <div
      style={{
        background: C.panel,
        border: `1px solid ${C.hairline}`,
        borderRadius: 3,
        opacity: s,
        transform: `translateY(${(1 - s) * 18}px)`,
        display: "flex",
        flexDirection: "column",
        ...style,
      }}
    >
      {title ? (
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            padding: "14px 20px",
            borderBottom: `1px solid ${C.hairline}`,
            fontSize: 22,
            fontWeight: 600,
            letterSpacing: 0.4,
            color: C.sub,
          }}
        >
          <span>{title}</span>
          {right}
        </div>
      ) : null}
      <div style={{ flex: 1, position: "relative" }}>{children}</div>
    </div>
  );
};

export const Counter: React.FC<{
  to: number;
  from?: number;
  start?: number;
  dur?: number;
  format?: (v: number) => string;
  style?: React.CSSProperties;
}> = ({ to, from = 0, start = 0, dur = 45, format = (v) => Math.round(v).toLocaleString("en-US"), style }) => {
  const frame = useCurrentFrame();
  const t = easeOut((frame - start) / dur);
  const v = from + (to - from) * t;
  return (
    <span style={{ fontFamily: MONO, fontVariantNumeric: "tabular-nums", fontWeight: 500, ...style }}>
      {format(v)}
    </span>
  );
};

export const Chip: React.FC<{ text: string; color?: string; style?: React.CSSProperties }> = ({
  text,
  color = C.blue,
  style,
}) => (
  <span
    style={{
      fontFamily: MONO,
      fontSize: 18,
      fontWeight: 500,
      color,
      border: `1px solid ${color}`,
      borderRadius: 3,
      padding: "3px 10px",
      letterSpacing: 1,
      whiteSpace: "nowrap",
      ...style,
    }}
  >
    {text}
  </span>
);

export const ProvisionalChip: React.FC<{ style?: React.CSSProperties }> = ({ style }) => (
  <Chip text="PROVISIONAL · WINDOW OPEN" color={C.dim} style={style} />
);

export const SceneTitle: React.FC<{
  kicker?: string;
  title: string;
  delay?: number;
  style?: React.CSSProperties;
}> = ({ kicker, title, delay = 0, style }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: frame - delay, fps, config: { damping: 17 } });
  return (
    <div style={{ opacity: s, transform: `translateY(${(1 - s) * 24}px)`, ...style }}>
      {kicker ? (
        <div style={{ fontFamily: MONO, fontSize: 22, color: C.blue, letterSpacing: 3, marginBottom: 10 }}>
          {kicker}
        </div>
      ) : null}
      <div style={{ fontSize: 56, fontWeight: 600, letterSpacing: -0.5 }}>{title}</div>
    </div>
  );
};

export const LowerThird: React.FC<{
  text: string;
  from: number;
  to: number;
  sub?: string;
}> = ({ text, from, to, sub }) => {
  const frame = useCurrentFrame();
  const inT = easeOut((frame - from) / 12);
  const outT = easeOut((to - frame) / 12);
  const o = Math.min(inT, outT);
  if (o <= 0) return null;
  return (
    <div
      style={{
        position: "absolute",
        left: 96,
        bottom: 56,
        opacity: o,
        transform: `translateY(${(1 - inT) * 14}px)`,
        borderLeft: `3px solid ${C.blue}`,
        paddingLeft: 22,
        maxWidth: 1500,
      }}
    >
      <div style={{ fontSize: 34, fontWeight: 500, color: C.text, lineHeight: 1.3 }}>{text}</div>
      {sub ? <div style={{ fontSize: 24, color: C.dim, marginTop: 6 }}>{sub}</div> : null}
    </div>
  );
};

export const FlowNode: React.FC<{
  x: number;
  y: number;
  w?: number;
  label: string;
  sub?: string;
  delay?: number;
  active?: boolean;
  dim?: boolean;
}> = ({ x, y, w = 220, label, sub, delay = 0, active, dim }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: frame - delay, fps, config: { damping: 15, mass: 0.7 } });
  return (
    <div
      style={{
        position: "absolute",
        left: x,
        top: y,
        width: w,
        opacity: dim ? 0.45 * s : s,
        transform: `scale(${0.85 + 0.15 * s})`,
        background: C.panel,
        border: `1px solid ${active ? C.blue : C.hairline}`,
        boxShadow: active ? `0 0 24px ${C.blueDeep}44` : "none",
        borderRadius: 3,
        padding: "14px 16px",
        textAlign: "center",
      }}
    >
      <div style={{ fontSize: 24, fontWeight: 600, color: active ? C.blue : C.text }}>{label}</div>
      {sub ? (
        <div style={{ fontSize: 18, color: C.dim, marginTop: 4, fontFamily: MONO }}>{sub}</div>
      ) : null}
    </div>
  );
};

export const FlowEdge: React.FC<{
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  delay?: number;
  dur?: number;
  particle?: { from: number; to: number };
  label?: string;
}> = ({ x1, y1, x2, y2, delay = 0, dur = 20, particle, label }) => {
  const frame = useCurrentFrame();
  const t = easeOut((frame - delay) / dur);
  const len = Math.hypot(x2 - x1, y2 - y1);
  let px = 0;
  let py = 0;
  let po = 0;
  if (particle) {
    const pt = (frame - particle.from) / (particle.to - particle.from);
    if (pt >= 0 && pt <= 1) {
      px = x1 + (x2 - x1) * pt;
      py = y1 + (y2 - y1) * pt;
      po = Math.min(1, pt * 8, (1 - pt) * 8);
    }
  }
  return (
    <svg style={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none" }}>
      <line
        x1={x1}
        y1={y1}
        x2={x1 + (x2 - x1) * t}
        y2={y1 + (y2 - y1) * t}
        stroke={C.hairline}
        strokeWidth={1.5}
        strokeDasharray={len}
      />
      {label && t > 0.9 ? (
        <text
          x={(x1 + x2) / 2}
          y={(y1 + y2) / 2 - 10}
          fill={C.faint}
          fontSize={17}
          fontFamily={MONO}
          textAnchor="middle"
        >
          {label}
        </text>
      ) : null}
      {po > 0 ? (
        <>
          <circle cx={px} cy={py} r={10} fill={C.blueDeep} opacity={po * 0.35} />
          <circle cx={px} cy={py} r={4.5} fill={C.blue} opacity={po} />
        </>
      ) : null}
    </svg>
  );
};

export const RegimeBadge: React.FC<{
  posture: string;
  delay?: number;
  size?: number;
}> = ({ posture, delay = 0, size = 26 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: frame - delay, fps, config: { damping: 14 } });
  const col = C.regime[posture] ?? C.dim;
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 10,
        opacity: s,
        fontFamily: MONO,
        fontSize: size,
        fontWeight: 500,
        color: col,
        border: `1px solid ${col}`,
        borderRadius: 3,
        padding: "6px 16px",
        letterSpacing: 2,
      }}
    >
      <span style={{ width: 10, height: 10, borderRadius: 5, background: col }} />
      {posture}
    </span>
  );
};

export const GateStamp: React.FC<{
  text: string;
  at: number;
  color?: string;
  style?: React.CSSProperties;
}> = ({ text, at, color = C.blue, style }) => {
  const frame = useCurrentFrame();
  const t = frame - at;
  if (t < 0) return null;
  const s = spring({ frame: t, fps: 30, config: { damping: 11, mass: 0.6 } });
  return (
    <div
      style={{
        position: "absolute",
        opacity: Math.min(1, t / 4),
        transform: `scale(${1.6 - 0.6 * s}) rotate(-6deg)`,
        border: `3px solid ${color}`,
        borderRadius: 3,
        color,
        fontFamily: MONO,
        fontWeight: 700,
        fontSize: 34,
        letterSpacing: 3,
        padding: "8px 22px",
        background: `${C.bg}cc`,
        ...style,
      }}
    >
      {text}
    </div>
  );
};

export const BarMeter: React.FC<{
  label: string;
  value: number;
  max: number;
  display: string;
  delay?: number;
  color?: string;
}> = ({ label, value, max, display, delay = 0, color = C.blue }) => {
  const frame = useCurrentFrame();
  const t = easeOut((frame - delay) / 40);
  const pct = Math.min(1, value / max) * t;
  return (
    <div style={{ marginBottom: 22 }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 22, marginBottom: 8 }}>
        <span style={{ color: C.sub }}>{label}</span>
        <span style={{ fontFamily: MONO, color: C.text }}>{display}</span>
      </div>
      <div style={{ height: 10, background: C.bg, border: `1px solid ${C.hairline}`, borderRadius: 3 }}>
        <div style={{ height: "100%", width: `${pct * 100}%`, background: color, borderRadius: 2 }} />
      </div>
    </div>
  );
};

export const CurveChart: React.FC<{
  series: { name: string; color: string; points: (number | null)[]; dash?: boolean }[];
  xLabels?: string[];
  delay?: number;
  drawDur?: number;
  yFormat?: (v: number) => string;
  style?: React.CSSProperties;
  legend?: boolean;
}> = ({ series, xLabels, delay = 0, drawDur = 60, yFormat = (v) => v.toFixed(0), style, legend = true }) => {
  const frame = useCurrentFrame();
  const t = easeOut((frame - delay) / drawDur);
  const w = 1000;
  const h = 420;
  const pad = { l: 90, r: 24, t: 20, b: 44 };
  const all = series.flatMap((s) => s.points.filter((p): p is number => p != null));
  const min = Math.min(...all);
  const max = Math.max(...all);
  const span = max - min || 1;
  const lo = min - span * 0.08;
  const hi = max + span * 0.08;
  const n = Math.max(...series.map((s) => s.points.length));
  const X = (i: number) => pad.l + (i / Math.max(1, n - 1)) * (w - pad.l - pad.r);
  const Y = (v: number) => pad.t + (1 - (v - lo) / (hi - lo)) * (h - pad.t - pad.b);
  return (
    <div style={style}>
      <svg viewBox={`0 0 ${w} ${h}`} style={{ width: "100%", display: "block" }}>
        {[0, 0.25, 0.5, 0.75, 1].map((g) => {
          const v = lo + (hi - lo) * g;
          return (
            <g key={g}>
              <line x1={pad.l} x2={w - pad.r} y1={Y(v)} y2={Y(v)} stroke={C.grid} strokeWidth={1} />
              <text x={pad.l - 10} y={Y(v) + 5} fill={C.faint} fontSize={17} fontFamily={MONO} textAnchor="end">
                {yFormat(v)}
              </text>
            </g>
          );
        })}
        {series.map((s, si) => {
          const pts = s.points
            .map((p, i) => (p == null ? null : `${X(i)},${Y(p)}`))
            .filter(Boolean)
            .join(" ");
          const visibleCount = Math.floor(s.points.length * t);
          const partial = s.points
            .slice(0, Math.max(2, visibleCount))
            .map((p, i) => (p == null ? null : `${X(i)},${Y(p)}`))
            .filter(Boolean)
            .join(" ");
          return (
            <polyline
              key={si}
              points={t >= 1 ? pts : partial}
              fill="none"
              stroke={s.color}
              strokeWidth={si === 0 ? 3 : 2}
              strokeDasharray={s.dash ? "6 6" : undefined}
              opacity={0.95}
            />
          );
        })}
        {xLabels?.map((l, i) => (
          <text
            key={i}
            x={pad.l + (i / Math.max(1, xLabels.length - 1)) * (w - pad.l - pad.r)}
            y={h - 12}
            fill={C.faint}
            fontSize={17}
            fontFamily={MONO}
            textAnchor="middle"
          >
            {l}
          </text>
        ))}
      </svg>
      {legend ? (
        <div style={{ display: "flex", gap: 28, marginTop: 8, flexWrap: "wrap" }}>
          {series.map((s, i) => {
            const o = easeOut((frame - delay - drawDur * 0.4 - i * 6) / 15);
            return (
              <span key={i} style={{ display: "inline-flex", alignItems: "center", gap: 8, opacity: o, fontSize: 20, color: C.sub }}>
                <span style={{ width: 22, height: 3, background: s.color, display: "inline-block" }} />
                {s.name}
              </span>
            );
          })}
        </div>
      ) : null}
    </div>
  );
};

export const Switch: React.FC<{
  label: string;
  sub: string;
  on: boolean;
  flipAt?: number;
  delay?: number;
}> = ({ label, sub, on, flipAt, delay = 0 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: frame - delay, fps, config: { damping: 16 } });
  const flipped = flipAt != null && frame >= flipAt;
  const state = flipped ? !on : on;
  const col = state ? C.blue : C.faint;
  const pulse = flipped ? Math.max(0, 1 - (frame - (flipAt ?? 0)) / 25) : 0;
  return (
    <div
      style={{
        opacity: s,
        background: C.panel,
        border: `1px solid ${pulse > 0 ? C.blue : C.hairline}`,
        boxShadow: pulse > 0 ? `0 0 ${30 * pulse}px ${C.blueDeep}66` : "none",
        borderRadius: 3,
        padding: "18px 22px",
        display: "flex",
        alignItems: "center",
        gap: 18,
      }}
    >
      <div
        style={{
          width: 58,
          height: 28,
          borderRadius: 14,
          border: `1px solid ${col}`,
          position: "relative",
          flexShrink: 0,
        }}
      >
        <div
          style={{
            position: "absolute",
            top: 3,
            left: state ? 32 : 3,
            width: 20,
            height: 20,
            borderRadius: 10,
            background: col,
            transition: "none",
          }}
        />
      </div>
      <div>
        <div style={{ fontSize: 23, fontWeight: 600 }}>{label}</div>
        <div style={{ fontSize: 18, color: C.dim, fontFamily: MONO, marginTop: 2 }}>{sub}</div>
      </div>
      <div style={{ marginLeft: "auto", fontFamily: MONO, fontSize: 19, color: col }}>
        {state ? "ARMED" : "TRIPPED"}
      </div>
    </div>
  );
};