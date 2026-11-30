export const L = {
  canvas: "#f5f6f8",
  card: "#ffffff",
  inset: "#f7f8fa",
  rule: "#d9dde3",
  ruleSoft: "#e8ecf2",
  ink: "#0f172a",
  sub: "#64748b",
  faint: "#94a3b8",
  blue: "#1d4ed8",
  blueSoft: "#e8efff",
  gain: "#047857",
  loss: "#dc2626",
};

export const FONT = "Inter, sans-serif";
export const MONO = "'JetBrains Mono', monospace";

export const FPS = 30;
export const W = 1920;
export const H = 1080;
export const BEAT = 270;
export const TOTAL = 2700;

export const easeOut = (t: number) => 1 - Math.pow(1 - Math.min(Math.max(t, 0), 1), 3);

export const rise = (frame: number, delay = 0, dur = 24) =>
  easeOut((frame - delay) / dur);