import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { L, FONT, MONO, rise } from "./theme";
import { Strip, Cap, Line } from "./bits";
import { Rail } from "./motion";
import {
  metrics,
  equityHistory,
  competitionEquity,
  competitionFills,
  distinctTickers,
  roundTrips,
  submissionStatus,
  spyReturn,
  vsSpy,
  policy,
  fmtUsd,
} from "../data/load";

const CHAPTERS = 11;

const STATUS = submissionStatus === "final_verified"
  ? "POST-CLOSE VERIFIED"
  : submissionStatus === "closed_window_unverified"
    ? "WINDOW CLOSED · POST-CLOSE UNVERIFIED"
    : "PROVISIONAL · WINDOW OPEN";

const signedPct = (value: number, digits = 4) => {
  const absolute = Math.abs(value).toFixed(digits);
  return `${value < 0 ? "−" : "+"}${absolute}%`;
};

const Backdrop: React.FC = () => (
  <>
    <div style={{ position: "absolute", inset: 0, background: `radial-gradient(circle at 82% 22%, rgba(79,140,255,0.12), transparent 34%), ${L.canvas}` }} />
    <div style={{ position: "absolute", inset: 0, opacity: 0.22, backgroundImage: `linear-gradient(${L.ruleSoft} 1px, transparent 1px), linear-gradient(90deg, ${L.ruleSoft} 1px, transparent 1px)`, backgroundSize: "120px 120px", maskImage: "linear-gradient(to bottom, black, transparent 78%)" }} />
  </>
);

const Frame: React.FC<{
  index: number;
  frames: number;
  frame: number;
  title: string;
  subtitle?: string;
  caption: React.ReactNode;
  children: React.ReactNode;
}> = ({ index, frames, frame, title, subtitle, caption, children }) => (
  <div style={{ position: "absolute", inset: 0, background: L.canvas }}>
    <Backdrop />
    <Strip />
    <div style={{ position: "absolute", left: 120, top: 78, display: "flex", alignItems: "baseline", gap: 22, opacity: rise(frame, 2, 18), transform: `translateY(${10 * (1 - rise(frame, 2, 18))}px)` }}>
      <span style={{ fontFamily: MONO, fontSize: 22, color: L.blue, fontWeight: 700 }}>{String(index + 1).padStart(2, "0")}</span>
      <span style={{ fontFamily: FONT, fontSize: 60, fontWeight: 700, color: L.ink, letterSpacing: -1.8 }}>{title}</span>
    </div>
    {subtitle ? <Line frame={frame} delay={9} x={120} y={152} w={1680} size={28} color={L.sub}>{subtitle}</Line> : null}
    {children}
    <Cap frame={frame} from={60}>{caption}</Cap>
    <Rail index={index} progress={frame / frames} total={CHAPTERS} />
  </div>
);

const Big: React.FC<{ frame: number; delay?: number; x: number; y: number; w: number; size: number; color?: string; children: React.ReactNode }> = ({ frame, delay = 10, x, y, w, size, color = L.ink, children }) => {
  const p = rise(frame, delay, 26);
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, fontFamily: MONO, fontSize: size, fontWeight: 700, color, letterSpacing: -1.8, fontVariantNumeric: "tabular-nums", opacity: p, transform: `translateY(${12 * (1 - p)}px)` }}>{children}</div>
  );
};

const Kicker: React.FC<{ frame: number; delay: number; x: number; y: number; w?: number; color?: string; children: React.ReactNode }> = ({ frame, delay, x, y, w = 700, color = L.faint, children }) => (
  <div style={{ position: "absolute", left: x, top: y, width: w, fontFamily: MONO, fontSize: 19, fontWeight: 700, letterSpacing: 2, color, opacity: rise(frame, delay, 18) }}>{children}</div>
);

const B0: React.FC = () => {
  const f = useCurrentFrame();
  const spokes = Array.from({ length: 20 }, (_, i) => i);
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <Backdrop />
      <Strip />
      <div style={{ position: "absolute", left: 120, top: 78, fontFamily: MONO, fontSize: 126, fontWeight: 700, color: L.blue, letterSpacing: -7, opacity: rise(f, 2, 20) }}>VETO</div>
      <Line frame={f} delay={7} x={120} y={236} w={1120} size={74} bold>AI proposes.</Line>
      <Line frame={f} delay={15} x={120} y={326} w={1120} size={74} bold>Code decides.</Line>
      <Line frame={f} delay={23} x={120} y={416} w={1120} size={74} bold>The guard trades.</Line>
      <Line frame={f} delay={34} x={120} y={532} w={1120} size={27} color={L.sub}>Moomoo x Qoder AI Paper Trading Agent Challenge</Line>
      <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
        <circle cx={1470} cy={372} r={202} fill="none" stroke={L.ruleSoft} strokeWidth={1} opacity={rise(f, 12, 24)} />
        <circle cx={1470} cy={372} r={126} fill="none" stroke={L.rule} strokeWidth={1} opacity={rise(f, 18, 24)} />
        {spokes.map((i) => {
          const angle = (i / 20) * Math.PI * 2 - Math.PI / 2;
          const p = rise(f, 14 + i, 14);
          const x1 = 1470 + Math.cos(angle) * 142;
          const y1 = 372 + Math.sin(angle) * 142;
          const x2 = 1470 + Math.cos(angle) * (142 + 38 * p);
          const y2 = 372 + Math.sin(angle) * (142 + 38 * p);
          return <line key={i} x1={x1} y1={y1} x2={x2} y2={y2} stroke={i % 5 === 0 ? L.blue : L.rule} strokeWidth={i % 5 === 0 ? 3 : 2} opacity={p} />;
        })}
        <circle cx={1470} cy={372} r={88} fill={L.blueSoft} stroke={L.blue} strokeWidth={2} opacity={rise(f, 24, 22)} />
        <text x={1470} y={360} textAnchor="middle" fill={L.ink} fontFamily={MONO} fontSize={28} fontWeight={700} opacity={rise(f, 30, 18)}>GUARD</text>
        <text x={1470} y={394} textAnchor="middle" fill={L.sub} fontFamily={MONO} fontSize={17} opacity={rise(f, 34, 18)}>SOLE WRITER</text>
      </svg>
      <div style={{ position: "absolute", left: 120, top: 674, display: "flex", gap: 58, opacity: rise(f, 44, 20) }}>
        {[
          ["20", "risk gates"],
          ["6", "research sleeves"],
          ["1", "broker writer"],
        ].map(([value, label]) => (
          <div key={label} style={{ display: "flex", alignItems: "baseline", gap: 14 }}>
            <span style={{ fontFamily: MONO, fontSize: 50, fontWeight: 700, color: L.ink }}>{value}</span>
            <span style={{ fontFamily: FONT, fontSize: 25, color: L.sub }}>{label}</span>
          </div>
        ))}
      </div>
      <Cap frame={f} from={56}>Real paper account 5830147 · Nov 17–27, 2026 · policy v1.6</Cap>
      <Rail index={0} progress={f / 120} total={CHAPTERS} />
    </div>
  );
};

const ACCOUNT_HISTORY = equityHistory.map((point) => ({ time: Date.parse(point.ts), equity: point.equity }));
const ACCOUNT_START = ACCOUNT_HISTORY[0].time;
const ACCOUNT_END = ACCOUNT_HISTORY[ACCOUNT_HISTORY.length - 1].time;
const ACCOUNT_MIN = Math.min(...ACCOUNT_HISTORY.map((point) => point.equity)) - 12;
const ACCOUNT_MAX = Math.max(...ACCOUNT_HISTORY.map((point) => point.equity)) + 12;
const accountX = (time: number) => 90 + ((time - ACCOUNT_START) / (ACCOUNT_END - ACCOUNT_START)) * 1070;
const accountY = (equity: number) => 18 + ((ACCOUNT_MAX - equity) / (ACCOUNT_MAX - ACCOUNT_MIN)) * 182;
const ACCOUNT_SEGMENTS: string[] = (() => {
  const segments: string[] = [];
  let path = "";
  ACCOUNT_HISTORY.forEach((point, i) => {
    const command = `${i === 0 ? "M" : "L"}${accountX(point.time).toFixed(2)},${accountY(point.equity).toFixed(2)}`;
    if (i > 0 && point.time - ACCOUNT_HISTORY[i - 1].time > 48 * 60 * 60 * 1000) {
      if (path) segments.push(path);
      path = command.replace(/^L/, "M");
    } else {
      path += command;
    }
  });
  if (path) segments.push(path);
  return segments;
})();
const ACCOUNT_LAST = ACCOUNT_HISTORY[ACCOUNT_HISTORY.length - 1];

const AccountEquity: React.FC<{ frame: number }> = ({ frame }) => {
  const p = rise(frame, 35, 70);
  return (
    <svg width={1180} height={250} viewBox="0 0 1180 250" style={{ position: "absolute", left: 120, top: 470 }}>
      {[100000, 99960, 99920].map((value) => (
        <g key={value}>
          <line x1={90} y1={accountY(value)} x2={1160} y2={accountY(value)} stroke={value === 100000 ? L.rule : L.ruleSoft} strokeWidth={1} strokeDasharray={value === 100000 ? "6 8" : undefined} />
          <text x={0} y={accountY(value) + 6} fill={L.faint} fontFamily={MONO} fontSize={20}>{value.toLocaleString("en-US")}</text>
        </g>
      ))}
      {ACCOUNT_SEGMENTS.map((path, i) => (
        <path key={i} d={path} fill="none" stroke={L.blue} strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} />
      ))}
      <circle cx={accountX(ACCOUNT_LAST.time)} cy={accountY(ACCOUNT_LAST.equity)} r={9} fill={L.loss} stroke={L.canvas} strokeWidth={4} opacity={rise(frame, 92, 20)} />
      <text x={90} y={238} fill={L.faint} fontFamily={MONO} fontSize={20}>NOV 19</text>
      <text x={1160} y={238} textAnchor="end" fill={L.faint} fontFamily={MONO} fontSize={20}>NOV 25 · LAST SEAL</text>
    </svg>
  );
};

const B1: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Frame index={1} frames={240} frame={f} title="Real broker data. One account." subtitle="Competition 5830147 only. Every other account is excluded." caption="Last seal: Nov 25, 19:10 UTC. No post-close verification.">
      <Kicker frame={f} delay={16} x={120} y={238} color={L.blue}>COMPETITION ACCOUNT</Kicker>
      <Big frame={f} delay={22} x={120} y={278} w={1180} size={104} color={L.blue}>5830147</Big>
      <Line frame={f} delay={30} x={120} y={410} w={1180} size={27} color={L.sub}>Broker history · {metrics.performance.observed_points} observed equity polls</Line>
      <AccountEquity frame={f} />
      <Line frame={f} delay={105} x={120} y={742} w={1180} size={25} color={L.sub}>One point per completed tick. Gaps are not filled.</Line>
      <div style={{ position: "absolute", left: 1330, top: 238, width: 1, height: 520, background: L.rule }} />
      <div style={{ position: "absolute", left: 1390, top: 246, width: 410, opacity: rise(f, 30, 24) }}>
        <div style={{ position: "absolute", top: 0, fontFamily: MONO, fontSize: 72, fontWeight: 700, color: L.blue }}>{metrics.performance.observed_points}</div>
        <div style={{ position: "absolute", top: 88, fontFamily: FONT, fontSize: 26, color: L.sub }}>observed equity polls</div>
        <div style={{ position: "absolute", top: 196, fontFamily: MONO, fontSize: 34, lineHeight: 1.25, fontWeight: 700, color: L.blue }}>NOV 25<br />19:10 UTC</div>
        <div style={{ position: "absolute", top: 298, fontFamily: FONT, fontSize: 26, color: L.sub }}>last broker seal</div>
        <div style={{ position: "absolute", top: 410, fontFamily: MONO, fontSize: 72, fontWeight: 700, color: L.ink }}>{metrics.trading.open_positions}</div>
        <div style={{ position: "absolute", top: 498, fontFamily: FONT, fontSize: 26, color: L.sub }}>open positions</div>
      </div>
    </Frame>
  );
};

const Node: React.FC<{ frame: number; delay: number; cx: number; cy: number; number: number; title: string; body: string; accent?: boolean }> = ({ frame, delay, cx, cy, number, title, body, accent }) => {
  const p = rise(frame, delay, 22);
  const color = accent ? L.blue : L.ink;
  return (
    <>
      <div style={{ position: "absolute", left: cx - 74, top: cy - 74, width: 148, height: 148, borderRadius: 74, border: `2px solid ${accent ? L.blue : L.rule}`, background: accent ? L.blueSoft : L.canvas, display: "flex", alignItems: "center", justifyContent: "center", opacity: p, transform: `scale(${0.82 + 0.18 * p})` }}>
        <span style={{ fontFamily: MONO, fontSize: 48, fontWeight: 700, color }}>{number}</span>
      </div>
      <div style={{ position: "absolute", left: cx - 190, top: cy + 100, width: 380, textAlign: "center", opacity: p, transform: `translateY(${10 * (1 - p)}px)` }}>
        <div style={{ fontFamily: FONT, fontSize: 33, fontWeight: 700, color: L.ink }}>{title}</div>
        <div style={{ fontFamily: FONT, fontSize: 23, lineHeight: 1.35, color: L.sub, marginTop: 8 }}>{body}</div>
      </div>
    </>
  );
};

const Connector: React.FC<{ frame: number; delay: number; x1: number; x2: number; y: number }> = ({ frame, delay, x1, x2, y }) => {
  const p = rise(frame, delay, 24);
  return (
    <g opacity={p}>
      <line x1={x1} y1={y} x2={x1 + (x2 - x1) * p} y2={y} stroke={L.rule} strokeWidth={3} />
      <path d={`M${x2 - 13} ${y - 9} L${x2} ${y} L${x2 - 13} ${y + 9}`} fill="none" stroke={L.blue} strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" />
    </g>
  );
};

const B2: React.FC = () => {
  const f = useCurrentFrame();
  const centers = [270, 690, 1110, 1530];
  const dot = interpolate(f, [65, 215], [270, 1530], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const steps = [
    ["Fresh data", "Fresh quote · right account"],
    ["20 risk gates", "Limits before opinion"],
    ["AI review", "Veto or shrink only"],
    ["Guard order", "Only broker path"],
  ];
  return (
    <Frame index={2} frames={270} frame={f} title="How an order gets through." subtitle="Four stages. No model can skip one." caption="The reviewer can veto. Only the guard can write an order.">
      <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
        {centers.slice(0, -1).map((cx, i) => <Connector key={cx} frame={f} delay={26 + i * 28} x1={cx + 86} x2={centers[i + 1] - 86} y={438} />)}
        <circle cx={dot} cy={438} r={10} fill={L.blue} opacity={rise(f, 65, 16)} />
        <circle cx={dot} cy={438} r={22} fill="none" stroke={L.blue} strokeWidth={2} opacity={rise(f, 65, 16) * 0.35} />
      </svg>
      {steps.map(([title, body], i) => <Node key={title} frame={f} delay={18 + i * 28} cx={centers[i]} cy={438} number={i + 1} title={title} body={body} accent={i === 3} />)}
      <Line frame={f} delay={150} x={120} y={770} w={1680} size={42} bold>Rules first. Model second. Broker last.</Line>
    </Frame>
  );
};

const B3: React.FC = () => {
  const f = useCurrentFrame();
  const centers = [270, 690, 1110, 1530];
  const pulse = interpolate(f, [90, 280], [270, 1530], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const roles = [
    ["Desk chief", "Coordinates phases · no order tools"],
    ["Chart + flow", "Disjoint price / news inputs"],
    ["Red team", "Different model · veto or shrink"],
    ["Guard", "Rechecks R1–R20 · writes orders"],
  ];
  return (
    <Frame index={3} frames={330} frame={f} title="Many agents. One write path." subtitle="Qoder Cloud coordinates specialists; code combines their judgment." caption="Stage 2 routes gate-clean proposals to the guard. Exceptions still fail closed.">
      <Kicker frame={f} delay={18} x={120} y={238} color={L.blue}>QODER CLOUD · SEPARATION OF DUTIES</Kicker>
      <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
        {centers.slice(0, -1).map((cx, i) => <Connector key={cx} frame={f} delay={30 + i * 34} x1={cx + 86} x2={centers[i + 1] - 86} y={438} />)}
        <circle cx={pulse} cy={438} r={11} fill={L.blue} opacity={rise(f, 90, 18)} />
        <circle cx={pulse} cy={438} r={25} fill="none" stroke={L.blue} strokeWidth={2} opacity={rise(f, 90, 18) * 0.3} />
      </svg>
      {roles.map(([title, body], i) => <Node key={title} frame={f} delay={22 + i * 34} cx={centers[i]} cy={438} number={i + 1} title={title} body={body} accent={i === 3} />)}
      <div style={{ position: "absolute", left: 120, top: 716, width: 1680, height: 1, background: L.rule, opacity: rise(f, 165, 24) }} />
      <Kicker frame={f} delay={180} x={120} y={748} color={L.blue}>AUTOMATION</Kicker>
      <Line frame={f} delay={195} x={120} y={786} w={520} size={29} bold>5-minute autopilot</Line>
      <Line frame={f} delay={210} x={680} y={786} w={520} size={29} bold>6 content-hashed skills</Line>
      <Line frame={f} delay={225} x={1240} y={786} w={560} size={29} bold>Read-only cockpit + logs</Line>
    </Frame>
  );
};

const Gauge: React.FC<{ frame: number; delay: number; cx: number; cy: number; value: string; label: string }> = ({ frame, delay, cx, cy, value, label }) => {
  const p = rise(frame, delay, 34);
  const r = 112;
  const circumference = 2 * Math.PI * r;
  const arc = circumference * 0.76;
  return (
    <g opacity={p}>
      <circle cx={cx} cy={cy} r={r} fill="none" stroke={L.ruleSoft} strokeWidth={15} strokeDasharray={`${arc} ${circumference}`} transform={`rotate(133 ${cx} ${cy})`} />
      <circle cx={cx} cy={cy} r={r} fill="none" stroke={L.blue} strokeWidth={15} strokeLinecap="round" strokeDasharray={`${arc * p} ${circumference}`} transform={`rotate(133 ${cx} ${cy})`} />
      <text x={cx} y={cy + 10} textAnchor="middle" fill={L.ink} fontFamily={MONO} fontSize={54} fontWeight={700}>{value}</text>
      <text x={cx} y={cy + 44} textAnchor="middle" fill={L.faint} fontFamily={MONO} fontSize={16} letterSpacing={2}>MAX</text>
      <text x={cx} y={cy + 176} textAnchor="middle" fill={L.sub} fontFamily={FONT} fontSize={26} fontWeight={600}>{label}</text>
    </g>
  );
};

const B4: React.FC = () => {
  const f = useCurrentFrame();
  const limits = policy.limits;
  return (
    <Frame index={4} frames={240} frame={f} title="Safety rails stay on." subtitle="Policy v1.6 · FULL posture · all limits active." caption="Soft stops depend on scheduler checks. Delays and missing data remain risks.">
      <Kicker frame={f} delay={18} x={120} y={266}>DAILY LOSS THRESHOLDS</Kicker>
      <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
        <line x1={120} y1={414} x2={1020} y2={414} stroke={L.rule} strokeWidth={8} strokeLinecap="round" opacity={rise(f, 22, 20)} />
        <line x1={120} y1={414} x2={795} y2={414} stroke={L.blue} strokeWidth={8} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - rise(f, 30, 42)} />
        <line x1={795} y1={414} x2={1020} y2={414} stroke={L.loss} strokeWidth={8} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - rise(f, 58, 34)} />
        {[120, 795, 1020].map((x, i) => <circle key={x} cx={x} cy={414} r={12} fill={i === 2 ? L.loss : L.blue} stroke={L.canvas} strokeWidth={5} opacity={rise(f, 28 + i * 20, 18)} />)}
        <text x={120} y={372} fill={L.sub} fontFamily={MONO} fontSize={24}>0%</text>
        <text x={795} y={372} textAnchor="middle" fill={L.loss} fontFamily={MONO} fontSize={32} fontWeight={700}>−1.5%</text>
        <text x={1020} y={372} textAnchor="middle" fill={L.loss} fontFamily={MONO} fontSize={32} fontWeight={700}>−2%</text>
        <text x={795} y={478} textAnchor="middle" fill={L.ink} fontFamily={FONT} fontSize={30} fontWeight={600}>Halt new entries</text>
        <text x={1020} y={478} textAnchor="middle" fill={L.ink} fontFamily={FONT} fontSize={30} fontWeight={600}>Flatten</text>
        <text x={120} y={566} fill={L.faint} fontFamily={MONO} fontSize={18} letterSpacing={1}>THRESHOLDS — NOT OBSERVED LOSS</text>
      </svg>
      <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
        <Gauge frame={f} delay={42} cx={1320} cy={392} value={`${limits.single_notional_competition_cap_pct}%`} label="Single-name cap" />
        <Gauge frame={f} delay={66} cx={1640} cy={392} value={`${limits.portfolio_heat_max_pct}%`} label="Portfolio heat" />
      </svg>
    </Frame>
  );
};

const Stat: React.FC<{ frame: number; delay: number; x: number; y: number; w: number; value: string; label: string; detail?: string; tone: "gain" | "loss" | "blue"; size?: number }> = ({ frame, delay, x, y, w, value, label, detail, tone, size = 88 }) => {
  const p = rise(frame, delay, 24);
  const color = tone === "gain" ? L.gain : tone === "loss" ? L.loss : L.blue;
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, opacity: p, transform: `translateY(${12 * (1 - p)}px)` }}>
      <div style={{ fontFamily: MONO, fontSize: size, lineHeight: 1, fontWeight: 700, letterSpacing: -2, color }}>{value}</div>
      <div style={{ fontFamily: FONT, fontSize: 28, fontWeight: 600, color: L.ink, marginTop: 12 }}>{label}</div>
      {detail ? <div style={{ fontFamily: FONT, fontSize: 22, color: L.sub, marginTop: 5 }}>{detail}</div> : null}
    </div>
  );
};

const B5: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Frame index={5} frames={330} frame={f} title="Strong controls. Weak outcome." subtitle="Auditability was strong. Breadth and reliability were not." caption="Conservative entries + operational friction left too few trades to prove an edge.">
      <Kicker frame={f} delay={16} x={120} y={238} color={L.gain}>WORKED</Kicker>
      <Kicker frame={f} delay={24} x={1060} y={238} color={L.loss}>FAILED</Kicker>
      <div style={{ position: "absolute", left: 960, top: 236, width: 1, height: 600, background: L.rule }} />
      <Stat frame={f} delay={30} x={120} y={300} w={740} value={String(metrics.performance.observed_points)} label="sealed equity polls" tone="gain" />
      <Stat frame={f} delay={68} x={120} y={478} w={740} value="20" label="deterministic risk gates" tone="gain" />
      <Stat frame={f} delay={106} x={120} y={656} w={740} value="0" label="open positions at the last seal" tone="gain" />
      <Stat frame={f} delay={40} x={1060} y={300} w={700} value={String(metrics.cloud.run_status.failed)} label="failed schedule runs" detail={`${metrics.cloud.autopilot_and_schedule_runs} total runs, including development`} tone="loss" />
      <Stat frame={f} delay={78} x={1060} y={478} w={700} value={String(competitionFills)} label="filled orders" detail={`${roundTrips} closed round trips`} tone="loss" />
      <Stat frame={f} delay={116} x={1060} y={656} w={700} value="2 / 3" label="required distinct tickers" detail={distinctTickers.join(" + ")} tone="loss" size={76} />
    </Frame>
  );
};

const HISTORY = equityHistory.map((point) => ({ time: Date.parse(point.ts), equity: point.equity }));
const HISTORY_START = HISTORY[0].time;
const HISTORY_END = HISTORY[HISTORY.length - 1].time;
const CHART_X = 120;
const CHART_Y = 24;
const CHART_W = 1400;
const CHART_H = 280;
const CHART_MIN = 99900;
const CHART_MAX = 100040;
const chartX = (time: number) => CHART_X + ((time - HISTORY_START) / (HISTORY_END - HISTORY_START)) * CHART_W;
const chartY = (equity: number) => CHART_Y + ((CHART_MAX - equity) / (CHART_MAX - CHART_MIN)) * CHART_H;
const CHART_SEGMENTS: string[] = (() => {
  const segments: string[] = [];
  let path = "";
  HISTORY.forEach((point, i) => {
    const command = `${i === 0 ? "M" : "L"}${chartX(point.time).toFixed(2)},${chartY(point.equity).toFixed(2)}`;
    if (i > 0 && point.time - HISTORY[i - 1].time > 48 * 60 * 60 * 1000) {
      if (path) segments.push(path);
      path = command.replace(/^L/, "M");
    } else {
      path += command;
    }
  });
  if (path) segments.push(path);
  return segments;
})();
const LAST_HISTORY = HISTORY[HISTORY.length - 1];

const EquityChart: React.FC<{ frame: number }> = ({ frame }) => {
  const p = rise(frame, 18, 60);
  return (
    <svg width={1680} height={350} viewBox="0 0 1680 350" style={{ position: "absolute", left: 120, top: 205, overflow: "visible" }}>
      {[100000, 99960, 99920].map((value) => (
        <g key={value}>
          <line x1={CHART_X} y1={chartY(value)} x2={CHART_X + CHART_W} y2={chartY(value)} stroke={value === 100000 ? L.rule : L.ruleSoft} strokeWidth={1} strokeDasharray={value === 100000 ? "6 8" : undefined} />
          <text x={CHART_X + CHART_W + 22} y={chartY(value) + 6} fill={L.faint} fontFamily={MONO} fontSize={20}>{value.toLocaleString("en-US")}</text>
        </g>
      ))}
      {CHART_SEGMENTS.map((path, i) => (
        <path key={i} d={path} fill="none" stroke={L.blue} strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} />
      ))}
      <circle cx={chartX(LAST_HISTORY.time)} cy={chartY(LAST_HISTORY.equity)} r={9} fill={L.loss} stroke={L.canvas} strokeWidth={4} opacity={rise(frame, 72, 18)} />
      <text x={CHART_X} y={336} fill={L.faint} fontFamily={MONO} fontSize={20}>NOV 19</text>
      <text x={CHART_X + CHART_W} y={336} textAnchor="end" fill={L.faint} fontFamily={MONO} fontSize={20}>NOV 25 · LAST SEAL</text>
    </svg>
  );
};

const B6: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Frame index={6} frames={270} frame={f} title="The result, without smoothing." subtitle="Observed polls only · last seal Nov 25, 19:10 UTC" caption="No post-close broker snapshot. This is not a verified Nov 27 close.">
      <EquityChart frame={f} />
      <Big frame={f} delay={28} x={120} y={620} w={780} size={90}>{fmtUsd(competitionEquity, 2)}</Big>
      <div style={{ position: "absolute", left: 120, top: 730, display: "flex", gap: 42, opacity: rise(f, 44, 24) }}>
        <span style={{ fontFamily: MONO, fontSize: 34, fontWeight: 700, color: L.loss }}>{signedPct(metrics.performance.return_pct)}</span>
        <span style={{ fontFamily: FONT, fontSize: 30, color: L.sub }}>net P&L {fmtUsd(metrics.performance.pnl_usd, 2)}</span>
      </div>
      <div style={{ position: "absolute", left: 1000, top: 636, display: "flex", gap: 62, opacity: rise(f, 52, 24) }}>
        {[
          [String(competitionFills), "fills"],
          [String(roundTrips), "round trips"],
          [String(metrics.trading.open_positions), "open"],
        ].map(([value, label]) => (
          <div key={label}>
            <div style={{ fontFamily: MONO, fontSize: 58, fontWeight: 700, color: L.ink }}>{value}</div>
            <div style={{ fontFamily: FONT, fontSize: 24, color: L.sub, marginTop: 8 }}>{label}</div>
          </div>
        ))}
      </div>
      <div style={{ position: "absolute", left: 120, top: 824, display: "flex", alignItems: "center", gap: 14, opacity: rise(f, 76, 20) }}>
        <div style={{ width: 12, height: 12, borderRadius: 6, background: L.loss }} />
        <span style={{ fontFamily: MONO, fontSize: 20, fontWeight: 700, letterSpacing: 1, color: L.loss }}>{STATUS}</span>
      </div>
    </Frame>
  );
};

const LossBar: React.FC<{ frame: number; delay: number; y: number; label: string; sublabel: string; value: number; color: string }> = ({ frame, delay, y, label, sublabel, value, color }) => {
  const p = rise(frame, delay, 36);
  const right = 1560;
  const width = 1040 * Math.abs(value) / 1.5;
  return (
    <g opacity={rise(frame, delay, 18)}>
      <text x={120} y={y + 4} fill={L.ink} fontFamily={FONT} fontSize={34} fontWeight={700}>{label}</text>
      <text x={120} y={y + 38} fill={L.sub} fontFamily={FONT} fontSize={23}>{sublabel}</text>
      <line x1={right} y1={y - 12} x2={right - width * p} y2={y - 12} stroke={color} strokeWidth={34} strokeLinecap="butt" />
      <text x={1600} y={y - 3} fill={color} fontFamily={MONO} fontSize={32} fontWeight={700}>{signedPct(value, value === -0.0786 ? 4 : 3)}</text>
    </g>
  );
};

const B7: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Frame index={7} frames={180} frame={f} title="Market context, not a victory lap." subtitle="Both lost money. Their observation windows differ." caption="Different end dates. SPY excludes fees and dividends. Comparison is indicative only.">
      <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
        {[0, -0.5, -1, -1.5].map((tick) => {
          const x = 1560 - (Math.abs(tick) / 1.5) * 1040;
          return (
            <g key={tick}>
              <line x1={x} y1={270} x2={x} y2={550} stroke={L.ruleSoft} strokeWidth={1} />
              <text x={x} y={586} textAnchor="middle" fill={L.faint} fontFamily={MONO} fontSize={20}>{tick === 0 ? "0%" : `${tick}%`}</text>
            </g>
          );
        })}
        <LossBar frame={f} delay={22} y={325} label="Veto" sublabel="last sealed observation · Nov 25" value={metrics.performance.return_pct} color={L.blue} />
        <LossBar frame={f} delay={52} y={455} label="SPY" sublabel="Nov 17 open → Nov 27 close" value={spyReturn ?? 0} color={L.sub} />
      </svg>
      <Big frame={f} delay={76} x={120} y={646} w={640} size={70} color={L.blue}>+{(vsSpy ?? 0).toFixed(4)} pp</Big>
      <Line frame={f} delay={88} x={120} y={728} w={680} size={31} bold>Indicative only.</Line>
      <svg width={780} height={180} style={{ position: "absolute", left: 980, top: 638 }}>
        <text x={0} y={20} fill={L.sub} fontFamily={MONO} fontSize={20}>DIFFERENT END DATES</text>
        <line x1={0} y1={66} x2={600} y2={66} stroke={L.blue} strokeWidth={4} strokeLinecap="round" opacity={rise(f, 76, 28)} />
        <line x1={0} y1={120} x2={730} y2={120} stroke={L.sub} strokeWidth={4} strokeLinecap="round" opacity={rise(f, 88, 28)} />
        <circle cx={600} cy={66} r={8} fill={L.blue} opacity={rise(f, 88, 18)} />
        <circle cx={730} cy={120} r={8} fill={L.sub} opacity={rise(f, 98, 18)} />
        <text x={0} y={52} fill={L.blue} fontFamily={FONT} fontSize={23}>Veto ends Nov 25</text>
        <text x={0} y={158} fill={L.sub} fontFamily={FONT} fontSize={23}>SPY ends Nov 27</text>
      </svg>
    </Frame>
  );
};

const B8: React.FC = () => {
  const f = useCurrentFrame();
  const credits = metrics.cloud.credits;
  const total = credits.total_measured;
  const ledgerWidth = 980 * credits.ledger_credits / total;
  const scheduledWidth = 980 * credits.scheduled_session_credits / total;
  const radius = 132;
  const circumference = 2 * Math.PI * radius;
  const completed = metrics.cloud.run_status.completed;
  const failed = metrics.cloud.run_status.failed;
  const skipped = metrics.cloud.run_status.skipped;
  const runs = metrics.cloud.autopilot_and_schedule_runs;
  const completedLength = circumference * completed / runs;
  const failedLength = circumference * failed / runs;
  const skippedLength = circumference * skipped / runs;
  return (
    <Frame index={8} frames={180} frame={f} title="Cloud usage, measured." subtitle="Measured lower bound from local + scheduled-session evidence." caption="Not account-wide billing. Missing delegated sessions are excluded.">
      <Big frame={f} delay={18} x={120} y={244} w={1000} size={108} color={L.blue}>{total.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</Big>
      <Line frame={f} delay={30} x={120} y={376} w={900} size={33} color={L.sub}>measured credits</Line>
      <div style={{ position: "absolute", left: 120, top: 438, width: 980, height: 30, background: L.ruleSoft, borderRadius: 3, overflow: "hidden", opacity: rise(f, 38, 20) }}>
        <div style={{ width: ledgerWidth * rise(f, 42, 45), height: 30, background: L.blue, position: "absolute", left: 0 }} />
        <div style={{ width: scheduledWidth * rise(f, 52, 50), height: 30, background: L.sub, position: "absolute", left: ledgerWidth }} />
      </div>
      <div style={{ position: "absolute", left: 120, top: 492, display: "flex", gap: 54, opacity: rise(f, 62, 22) }}>
        <div><span style={{ fontFamily: MONO, fontSize: 28, fontWeight: 700, color: L.blue }}>{credits.ledger_credits.toFixed(2)}</span><span style={{ fontFamily: FONT, fontSize: 24, color: L.sub, marginLeft: 10 }}>ledger</span></div>
        <div><span style={{ fontFamily: MONO, fontSize: 28, fontWeight: 700, color: L.ink }}>{credits.scheduled_session_credits.toFixed(2)}</span><span style={{ fontFamily: FONT, fontSize: 24, color: L.sub, marginLeft: 10 }}>scheduled</span></div>
      </div>
      <Stat frame={f} delay={78} x={120} y={620} w={500} value={String(metrics.cloud.sessions_metered)} label="metered sessions" tone="blue" size={72} />
      <Stat frame={f} delay={96} x={570} y={620} w={500} value={String(credits.ledger_runs)} label="local ledger runs" tone="blue" size={72} />
      <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
        <g transform="translate(1320 390) rotate(-90)" opacity={rise(f, 26, 24)}>
          <circle r={radius} fill="none" stroke={L.ruleSoft} strokeWidth={28} />
          <circle r={radius} fill="none" stroke={L.blue} strokeWidth={28} strokeDasharray={`${Math.max(0, completedLength - 4)} ${circumference - Math.max(0, completedLength - 4)}`} />
          <circle r={radius} fill="none" stroke={L.loss} strokeWidth={28} strokeDasharray={`${Math.max(0, failedLength - 4)} ${circumference - Math.max(0, failedLength - 4)}`} strokeDashoffset={-completedLength} />
          <circle r={radius} fill="none" stroke={L.faint} strokeWidth={28} strokeDasharray={`${Math.max(0, skippedLength - 4)} ${circumference - Math.max(0, skippedLength - 4)}`} strokeDashoffset={-(completedLength + failedLength)} />
        </g>
        <text x={1320} y={382} textAnchor="middle" fill={L.ink} fontFamily={MONO} fontSize={60} fontWeight={700} opacity={rise(f, 38, 20)}>{runs}</text>
        <text x={1320} y={420} textAnchor="middle" fill={L.sub} fontFamily={FONT} fontSize={25} opacity={rise(f, 46, 20)}>schedule runs</text>
        {[
          [L.blue, completed, "completed"],
          [L.loss, failed, "failed"],
          [L.faint, skipped, "skipped"],
        ].map(([color, value, label], i) => (
          <g key={String(label)} opacity={rise(f, 56 + i * 14, 20)}>
            <circle cx={1520} cy={320 + i * 66} r={7} fill={String(color)} />
            <text x={1542} y={327 + i * 66} fill={L.ink} fontFamily={MONO} fontSize={29} fontWeight={700}>{value}</text>
            <text x={1620} y={327 + i * 66} fill={L.sub} fontFamily={FONT} fontSize={23}>{label}</text>
          </g>
        ))}
      </svg>
    </Frame>
  );
};

const Cause: React.FC<{ frame: number; delay: number; x: number; index: string; metric: string; title: string; body: string; tone: "loss" | "blue" }> = ({ frame, delay, x, index, metric, title, body, tone }) => {
  const p = rise(frame, delay, 26);
  const color = tone === "loss" ? L.loss : L.blue;
  return (
    <div style={{ position: "absolute", left: x, top: 238, width: 500, opacity: p, transform: `translateY(${14 * (1 - p)}px)` }}>
      <div style={{ height: 4, width: 84, background: color, marginBottom: 22 }} />
      <div style={{ fontFamily: MONO, fontSize: 18, fontWeight: 700, letterSpacing: 2, color: L.faint }}>{index}</div>
      <div style={{ fontFamily: MONO, fontSize: 54, fontWeight: 700, color, marginTop: 8 }}>{metric}</div>
      <div style={{ fontFamily: FONT, fontSize: 31, fontWeight: 700, color: L.ink, marginTop: 12 }}>{title}</div>
      <div style={{ fontFamily: FONT, fontSize: 24, lineHeight: 1.35, color: L.sub, marginTop: 10 }}>{body}</div>
    </div>
  );
};

const B9: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Frame index={9} frames={270} frame={f} title="Why the result stayed weak." subtitle="Careful engineering reduced risk. It did not create a proven trading edge." caption="No post-close broker seal. No invented close. No Sharpe claim.">
      <Cause frame={f} delay={18} x={120} index="01 · TOO FEW ENTRIES" metric={`${competitionFills} fills`} title="Narrow participation" body="Conservative filters and disabled negative-OOS sleeves left only BMY + TEAM." tone="blue" />
      <Cause frame={f} delay={38} x={710} index="02 · OPERATIONAL DRAG" metric={`${metrics.cloud.run_status.failed} failed`} title="Execution friction" body="Stale-data and preclear defects suppressed otherwise eligible paths." tone="loss" />
      <Cause frame={f} delay={58} x={1300} index="03 · NO PROVEN EDGE" metric="2 tickers" title="Sample too small" body="Two round trips cannot validate alpha; live v1.6 performance remains unproven." tone="loss" />
      <div style={{ position: "absolute", left: 120, top: 594, width: 1680, height: 1, background: L.rule, opacity: rise(f, 100, 22) }} />
      <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
        <line x1={160} y1={706} x2={960} y2={706} stroke={L.blue} strokeWidth={5} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - rise(f, 110, 42)} />
        <line x1={960} y1={706} x2={1720} y2={706} stroke={L.loss} strokeWidth={5} strokeDasharray="10 12" pathLength={1} strokeDashoffset={1 - rise(f, 140, 48)} />
        {[160, 960, 1720].map((x, i) => <circle key={x} cx={x} cy={706} r={13} fill={i === 2 ? L.loss : L.blue} stroke={L.canvas} strokeWidth={5} opacity={rise(f, 112 + i * 28, 18)} />)}
        <text x={160} y={650} fill={L.blue} fontFamily={MONO} fontSize={23} fontWeight={700}>NOV 17</text>
        <text x={960} y={650} textAnchor="middle" fill={L.blue} fontFamily={MONO} fontSize={23} fontWeight={700}>NOV 25 · LAST SEAL</text>
        <text x={1720} y={650} textAnchor="end" fill={L.loss} fontFamily={MONO} fontSize={23} fontWeight={700}>NOV 27 · CLOSE</text>
        <text x={160} y={758} fill={L.ink} fontFamily={FONT} fontSize={29} fontWeight={700}>Window opens</text>
        <text x={960} y={758} textAnchor="middle" fill={L.ink} fontFamily={FONT} fontSize={29} fontWeight={700}>$99,921.375 observed</text>
        <text x={1720} y={758} textAnchor="end" fill={L.loss} fontFamily={FONT} fontSize={29} fontWeight={700}>Post-close seal missing</text>
        <text x={1340} y={686} textAnchor="middle" fill={L.loss} fontFamily={MONO} fontSize={18} letterSpacing={1}>{metrics.submission_status.snapshot_lag_hours}h GAP</text>
      </svg>
      <Kicker frame={f} delay={180} x={120} y={824} w={620} color={L.loss}>closed_window_unverified</Kicker>
    </Frame>
  );
};

const B10: React.FC = () => {
  const f = useCurrentFrame();
  const centers = [270, 690, 1110, 1530];
  const labels = ["Source + skills", "Decision logs", "Broker seals", "Hashes"];
  return (
    <Frame index={10} frames={270} frame={f} title="Built to be inspected." subtitle="Runnable package · real evidence · trading disabled in the bundle" caption="A runnable package. Evidence designed to be checked.">
      <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
        {centers.slice(0, -1).map((cx, i) => <line key={cx} x1={cx + 58} y1={342} x2={centers[i + 1] - 58} y2={342} stroke={L.rule} strokeWidth={3} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - rise(f, 22 + i * 24, 30)} />)}
        {centers.map((cx, i) => (
          <g key={cx} opacity={rise(f, 18 + i * 24, 24)}>
            <circle cx={cx} cy={342} r={52} fill={i === 3 ? L.blueSoft : L.canvas} stroke={i === 3 ? L.blue : L.rule} strokeWidth={2} />
            <path d={`M${cx - 18} 342 L${cx - 5} 355 L${cx + 21} 327`} fill="none" stroke={i === 3 ? L.blue : L.gain} strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" />
            <text x={cx} y={438} textAnchor="middle" fill={L.ink} fontFamily={FONT} fontSize={29} fontWeight={700}>{labels[i]}</text>
          </g>
        ))}
      </svg>
      <Kicker frame={f} delay={110} x={120} y={552}>INSPECT THE POLICY LOCALLY</Kicker>
      <Line frame={f} delay={122} x={120} y={596} w={900} size={31} mono bold>python3.11 scripts/risk_gate.py</Line>
      <Line frame={f} delay={134} x={120} y={648} w={900} size={31} mono bold>--print-config</Line>
      <Big frame={f} delay={92} x={1130} y={536} w={280} size={82}>894</Big>
      <Line frame={f} delay={104} x={1130} y={632} w={280} size={25} color={L.sub}>full-suite tests</Line>
      <Big frame={f} delay={112} x={1500} y={536} w={300} size={82} color={L.blue}>133</Big>
      <Line frame={f} delay={124} x={1500} y={632} w={300} size={25} color={L.sub}>isolated bundle tests</Line>
      <Line frame={f} delay={165} x={120} y={760} w={1100} size={42} bold>Auditable by design.</Line>
      <Line frame={f} delay={182} x={120} y={820} w={1400} size={27} color={L.sub}>Real results. Explicit limitations. No synthetic finality.</Line>
    </Frame>
  );
};

export const BEATS: { Comp: React.FC; frames: number }[] = [
  { Comp: B0, frames: 120 },
  { Comp: B1, frames: 240 },
  { Comp: B2, frames: 270 },
  { Comp: B3, frames: 330 },
  { Comp: B4, frames: 240 },
  { Comp: B5, frames: 330 },
  { Comp: B6, frames: 270 },
  { Comp: B7, frames: 180 },
  { Comp: B8, frames: 180 },
  { Comp: B9, frames: 270 },
  { Comp: B10, frames: 270 },
];
