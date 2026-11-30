import React from "react";
import { Img as RImg, staticFile } from "remotion";
import { L, FONT, MONO, BEAT, rise } from "./theme";

export const Strip: React.FC = () => (
  <div style={{ position: "absolute", top: 0, left: 0, width: "100%", height: 48, borderBottom: `1px solid ${L.ruleSoft}`, display: "flex", alignItems: "center", justifyContent: "center" }}>
    <span style={{ fontFamily: MONO, fontSize: 16, letterSpacing: 2, color: L.faint }}>
      PAPER TRADING · SIMULATED FUNDS · NOT INVESTMENT ADVICE
    </span>
  </div>
);

export const Head: React.FC<{ index: string; title: string; frame: number }> = ({ index, title, frame }) => {
  const p = rise(frame, 4);
  return (
    <div style={{ position: "absolute", left: 120, top: 88, opacity: p, transform: `translateY(${14 * (1 - p)}px)`, display: "flex", alignItems: "baseline", gap: 18 }}>
      <span style={{ fontFamily: MONO, fontSize: 17, color: L.faint }}>{index}</span>
      <span style={{ fontFamily: FONT, fontSize: 40, fontWeight: 700, color: L.ink, letterSpacing: -0.5 }}>{title}</span>
    </div>
  );
};

export const Cap: React.FC<{ frame: number; from?: number; children: React.ReactNode }> = ({ frame, from = 70, children }) => {
  const p = rise(frame, from, 26);
  return (
    <div style={{ position: "absolute", left: 120, top: 916, width: 1680, minHeight: 90, opacity: p, transform: `translateY(${16 * (1 - p)}px)`, display: "flex", alignItems: "center", gap: 22 }}>
      <div style={{ width: 5, height: 48, background: L.blue, borderRadius: 2, flexShrink: 0 }} />
      <span style={{ fontFamily: FONT, fontSize: 30, fontWeight: 500, color: L.ink, lineHeight: 1.3 }}>{children}</span>
    </div>
  );
};

export const Num: React.FC<{
  frame: number; value: number; delay?: number; size: number; color?: string;
  fmt?: (v: number) => string; suffix?: string; suffixSize?: number; x: number; y: number; w?: number;
}> = ({ frame, value, delay = 10, size, color = L.ink, fmt, suffix, suffixSize, x, y, w = 900 }) => {
  const p = rise(frame, delay, 50);
  const v = value * p;
  const text = fmt ? fmt(v) : Math.round(v).toLocaleString("en-US");
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, fontFamily: MONO, fontWeight: 700, fontSize: size, color, fontVariantNumeric: "tabular-nums", letterSpacing: -1, opacity: Math.min(1, p * 3) }}>
      {text}
      {suffix ? <span style={{ fontSize: suffixSize ?? size * 0.32, fontWeight: 500, color: L.sub, fontFamily: FONT, letterSpacing: 0 }}>{"  "}{suffix}</span> : null}
    </div>
  );
};

export const Pic: React.FC<{ src: string; x: number; y: number; w: number; h: number; frame: number; delay?: number; dur?: number }> = ({ src, x, y, w, h, frame, delay = 8, dur = BEAT }) => {
  const p = rise(frame, delay, 30);
  const drift = 1 + 0.035 * Math.min(1, frame / dur);
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, height: h, border: `1px solid ${L.rule}`, borderRadius: 8, overflow: "hidden", background: L.inset, opacity: p, transform: `translateY(${18 * (1 - p)}px)` }}>
      <RImg src={staticFile(src)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${drift})` }} />
    </div>
  );
};

export const Line: React.FC<{ frame: number; delay: number; x: number; y: number; w: number; size?: number; color?: string; mono?: boolean; bold?: boolean; children: React.ReactNode }> = ({ frame, delay, x, y, w, size = 24, color = L.ink, mono = false, bold = false, children }) => {
  const p = rise(frame, delay);
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, fontFamily: mono ? MONO : FONT, fontSize: size, fontWeight: bold ? 700 : 400, color, lineHeight: 1.35, opacity: p, transform: `translateY(${12 * (1 - p)}px)` }}>
      {children}
    </div>
  );
};