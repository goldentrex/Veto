export const C = {
  bg: "#020617",
  bg2: "#0f172a",
  panel: "#0f172a",
  hairline: "#334155",
  grid: "#1e293b",
  blue: "#60a5fa",
  blueDeep: "#3b82f6",
  text: "#e2e8f0",
  sub: "#cbd5e1",
  dim: "#94a3b8",
  faint: "#64748b",
  gain: "#34d399",
  loss: "#fb7185",
  regime: {
    FULL: "#60a5fa",
    CAUTIOUS: "#cbd5e1",
    DEFENSE: "#94a3b8",
    LOCKDOWN: "#64748b",
  } as Record<string, string>,
};

export const FONT = "Inter, sans-serif";
export const MONO = "'JetBrains Mono', monospace";

export const FPS = 30;
export const W = 1920;
export const H = 1080;

export const SCENES = {
  S0: 240,
  S1: 420,
  S2: 900,
  S3: 420,
  S4: 720,
  S5: 360,
  S6: 360,
  S7: 180,
} as const;
export const TOTAL = Object.values(SCENES).reduce((a, b) => a + b, 0);

export const easeOut = (t: number) => 1 - Math.pow(1 - Math.min(Math.max(t, 0), 1), 3);

export const stagger = (frame: number, i: number, start = 0, gap = 3) =>
  Math.max(0, frame - start - i * gap);