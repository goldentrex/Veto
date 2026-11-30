// Snapshots real repo data into video/assets/data for the Remotion data layer.
// Run from video/: npm run snapshot   (cockpit must be up on :3100)
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { load as yamlLoad } from "js-yaml";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");
const OUT = path.resolve(HERE, "../assets/data");
fs.mkdirSync(OUT, { recursive: true });

const read = (rel) => JSON.parse(fs.readFileSync(path.join(ROOT, rel), "utf-8"));
const readYaml = (rel) => yamlLoad(fs.readFileSync(path.join(ROOT, rel), "utf-8"));
const write = (name, data) => {
  fs.writeFileSync(path.join(OUT, name), JSON.stringify(data, null, 1));
  console.log("wrote", name);
};

const metrics = read("submission/metrics.json");
const WINDOW_CLOSE_UTC = Date.parse("2026-11-27T18:00:00Z");
const provisional = metrics.provisional;
const status = metrics.submission_status?.state ?? (provisional ? "window_open" : "final_verified");
write("metrics.json", metrics);

const cockpitRes = await fetch("http://localhost:3100/api/cockpit");
if (!cockpitRes.ok) throw new Error(`cockpit API ${cockpitRes.status} — is :3100 running?`);
const cockpit = await cockpitRes.json();
write("cockpit.json", cockpit);

write("account.json", read("state/account.json"));
write("scorecards.json", read("state/scorecards.json"));

const history = fs
  .readFileSync(path.join(ROOT, "state/broker_live/history.jsonl"), "utf-8")
  .split("\n")
  .filter((l) => l.trim())
  .map((l) => JSON.parse(l));
write("equity_history.json", history);

const uni = readYaml("config/universe.yaml");
const count = (v) => (Array.isArray(v) ? v.length : 0);
write("universe.json", {
  leaders: count(uni.leaders),
  etfs: count(uni.etfs),
  orb_wide: count(uni.groups?.orb_wide),
  etf_rs: count(uni.groups?.etf_rs),
  ipo_probation: (uni.ipo_probation ?? []).map((p) => p.symbol),
  leader_symbols: (uni.leaders ?? []).map((l) => l.symbol),
});

const policy = readYaml("config/policy.yaml");
const resolved = read("state/policy_snapshot.json");
write("policy.json", {
  version: policy.version,
  risk_tier: policy.risk_tier,
  force_posture: policy.regime?.force_posture ?? null,
  sleeves: policy.sleeves,
  limits: resolved.limits,
  risk_per_trade_pct: resolved.risk_per_trade_pct,
  phases: policy.calendar?.phases ?? [],
  regime: policy.regime,
});

const proto = read("backtest/protocol_results.json");
const f = read("backtest/sleeve_f_results.json");
const e = read("backtest/sleeve_e_results.json");
const a = read("backtest/a_wide_results.json");
const comb = read("backtest/combined_v13_results.json");
write("backtest.json", {
  protocol: { weights: proto.weights, sleeves: proto.sleeves, combined: proto.combined },
  sleeve_f: { decision: f.decision, results: f.results, trades: Array.isArray(f.trades) ? f.trades.length : f.trades },
  sleeve_e: { weight: e.weight, pass: e.pass, weeks: e.weeks, oos_weeks: e.oos_weeks },
  a_wide: { decision: a.decision, results: a.results },
  combined: {
    common: {
      sessions: comb.common_window.sessions,
      return_pct: comb.common_window.return_pct,
      spy_return_pct: comb.common_window.spy_buy_hold.return_pct,
      trades_per_day: comb.common_window.trades_per_day,
      weeks_with_3plus: comb.common_window.weeks_with_3plus_tickers,
      weeks: comb.common_window.weeks,
    },
    oos: {
      sessions: comb.common_window_oos_part.sessions,
      return_pct: comb.common_window_oos_part.return_pct,
      spy_return_pct: comb.common_window_oos_part.spy_buy_hold.return_pct,
      sharpe: comb.common_window_oos_part.sharpe,
    },
    long: {
      first: comb.long_window_C_E.first,
      last: comb.long_window_C_E.last,
      sharpe: comb.long_window_C_E.sharpe,
      max_dd_pct: comb.long_window_C_E.max_dd_pct,
      spy_max_dd_pct: comb.long_window_C_E.spy_buy_hold.max_dd_pct,
    },
  },
});

write("meta.json", {
  captured_at: new Date().toISOString(),
  provisional,
  status,
  window: "2026-11-17 → 2026-11-27",
  window_close_utc: new Date(WINDOW_CLOSE_UTC).toISOString(),
  account_id: "5830147",
  note: metrics.as_of_note,
});
console.log(status.toUpperCase());