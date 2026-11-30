import React from "react";
import { OffthreadVideo, staticFile } from "remotion";
import { L, FONT, MONO, W, H, rise, easeOut } from "./theme";

export const Footage: React.FC<{
  name: string; x: number; y: number; w: number; h: number; frame: number;
  delay?: number; from?: number; rate?: number; dur?: number; drift?: number;
  zoom?: number; origin?: string;
}> = ({ name, x, y, w, h, frame, delay = 8, from = 0, rate = 1, dur = 360, drift = 0.04, zoom = 1, origin = "center" }) => {
  const p = rise(frame, delay, 30);
  const scale = zoom * (1 + drift * Math.min(1, frame / dur));
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, height: h, border: `1px solid ${L.rule}`, borderRadius: 8, overflow: "hidden", background: L.inset, opacity: p, transform: `translateY(${18 * (1 - p)}px)` }}>
      <OffthreadVideo
        src={staticFile(`footage/${name}.mp4`)}
        startFrom={Math.round(from * 30)}
        playbackRate={rate}
        muted
        style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${scale})`, transformOrigin: origin }}
      />
    </div>
  );
};

export const Callout: React.FC<{
  frame: number; delay: number; until?: number; x: number; y: number; tx: number; ty: number;
  children: React.ReactNode; align?: "left" | "right";
}> = ({ frame, delay, until, x, y, tx, ty, children, align = "left" }) => {
  const p = rise(frame, delay, 20) * (until ? 1 - rise(frame, until, 15) : 1);
  const lp = easeOut((frame - delay - 8) / 22) * (until ? 1 - rise(frame, until, 15) : 1);
  const anchorX = align === "left" ? x + 320 : x;
  return (
    <>
      <svg width={W} height={H} style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
        <line x1={anchorX} y1={y + 22} x2={tx} y2={ty} stroke={L.ink} strokeWidth={1.5}
          pathLength={1} strokeDasharray={1} strokeDashoffset={1 - lp} opacity={0.65} />
        <circle cx={tx} cy={ty} r={5} fill="none" stroke={L.blue} strokeWidth={2} opacity={lp} />
      </svg>
      <div style={{ position: "absolute", left: x, top: y, height: 44, padding: "0 20px", background: L.card, border: `1px solid ${L.rule}`, borderRadius: 4, display: "flex", alignItems: "center", opacity: p, transform: `translateY(${10 * (1 - p)}px)`, boxShadow: "0 2px 10px rgba(15,23,42,0.08)" }}>
        <span style={{ fontFamily: MONO, fontSize: 17, fontWeight: 500, color: L.ink, whiteSpace: "nowrap" }}>{children}</span>
      </div>
    </>
  );
};

export const DrawPath: React.FC<{
  frame: number; delay: number; dur?: number; d: string; stroke: string;
  strokeWidth?: number; dash?: string; x?: number; y?: number; w?: number; h?: number; fill?: string;
}> = ({ frame, delay, dur = 40, d, stroke, strokeWidth = 3, dash, x = 0, y = 0, w = W, h = H, fill = "none" }) => {
  const p = easeOut((frame - delay) / dur);
  return (
    <svg width={w} height={h} style={{ position: "absolute", left: x, top: y, pointerEvents: "none", overflow: "visible" }}>
      <path d={d} fill={fill} stroke={stroke} strokeWidth={strokeWidth} strokeLinecap="round"
        strokeDasharray={dash ?? 1} strokeDashoffset={dash ? 0 : 1 - p} pathLength={dash ? undefined : 1} opacity={dash ? Math.min(1, p * 2) : 1} />
    </svg>
  );
};

export const Rail: React.FC<{ index: number; progress: number; total?: number }> = ({ index, progress, total = 10 }) => {
  const frac = Math.min(1, (index + Math.min(1, progress)) / total);
  return (
    <>
      <div style={{ position: "absolute", left: 120, top: 1042, width: 1680, height: 3, background: L.ruleSoft }}>
        <div style={{ width: 1680 * frac, height: 3, background: L.blue }} />
      </div>
      {Array.from({ length: 9 }, (_, i) => (
        <div key={i} style={{ position: "absolute", left: 120 + 168 * (i + 1), top: 1040, width: 1, height: 7, background: L.rule }} />
      ))}
      <div style={{ position: "absolute", left: 120, top: 1052, fontFamily: MONO, fontSize: 15, color: L.faint, letterSpacing: 1 }}>
        {String(index + 1).padStart(2, "0")} / {String(total).padStart(2, "0")}
      </div>
    </>
  );
};

export const TypeOn: React.FC<{
  frame: number; delay: number; text: string; x: number; y: number; w?: number;
  size?: number; color?: string; cps?: number; bold?: boolean;
}> = ({ frame, delay, text, x, y, w = 1200, size = 44, color = L.ink, cps = 0.6, bold = true }) => {
  const n = Math.max(0, Math.min(text.length, Math.floor((frame - delay) * cps)));
  const caret = frame > delay && n < text.length && Math.floor(frame / 8) % 2 === 0;
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, fontFamily: MONO, fontSize: size, fontWeight: bold ? 700 : 400, color, letterSpacing: -0.5, whiteSpace: "pre" }}>
      {text.slice(0, n)}
      <span style={{ opacity: caret ? 1 : 0, color: L.blue }}>▍</span>
    </div>
  );
};

export const MeterBar: React.FC<{
  frame: number; delay: number; x: number; y: number; w: number;
  label: string; value: number; max: number; color?: string; valueText?: string; note?: string;
}> = ({ frame, delay, x, y, w, label, value, max, color = L.blue, valueText, note }) => {
  const p = rise(frame, delay, 40);
  const frac = Math.min(1, Math.abs(value) / max) * p;
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, opacity: rise(frame, delay, 20) }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT, fontSize: 18, color: L.sub, marginBottom: 8 }}>
        <span>{label}</span>
        <span style={{ fontFamily: MONO, fontWeight: 700, color: L.ink }}>{valueText ?? value}</span>
      </div>
      <div style={{ height: 14, background: L.ruleSoft, borderRadius: 2 }}>
        <div style={{ width: w * frac, height: 14, background: color, borderRadius: 2 }} />
      </div>
      {note ? <div style={{ marginTop: 6, fontFamily: MONO, fontSize: 14, color: L.faint }}>{note}</div> : null}
    </div>
  );
};

export const ChipTag: React.FC<{
  frame: number; delay: number; x?: number; y?: number; tone?: "ink" | "blue" | "loss" | "gain" | "faint"; children: React.ReactNode;
}> = ({ frame, delay, x, y, tone = "ink", children }) => {
  const colors = { ink: L.ink, blue: L.blue, loss: L.loss, gain: L.gain, faint: L.sub };
  const c = colors[tone];
  const p = rise(frame, delay, 18);
  const pos = x == null ? { position: "relative" as const } : { position: "absolute" as const, left: x, top: y };
  return (
    <div style={{ ...pos, height: 38, padding: "0 16px", border: `1.5px solid ${c}`, borderRadius: 3, display: "flex", alignItems: "center", opacity: p, transform: `scale(${0.9 + 0.1 * p})`, background: L.card }}>
      <span style={{ fontFamily: MONO, fontSize: 16, fontWeight: 700, letterSpacing: 1, color: c }}>{children}</span>
    </div>
  );
};