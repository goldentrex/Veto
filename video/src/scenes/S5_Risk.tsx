import React from "react";
import { useCurrentFrame } from "remotion";
import { C, MONO, easeOut } from "../theme";
import { GridBg, SceneTitle, LowerThird, Chip, Switch, BarMeter, RegimeBadge, PanelFrame } from "../components/primitives";
import { policy } from "../data/load";

const FLIP = 150;

export const S5_Risk: React.FC = () => {
  const frame = useCurrentFrame();
  const lim = policy.limits ?? {};
  const locked = frame >= FLIP + 12;
  return (
    <GridBg>
      <SceneTitle kicker="RISK CONTROLS" title="The breakers stay armed" style={{ position: "absolute", left: 96, top: 64 }} />
      <Chip text="SIMULATED STRESS TEST" color={C.dim} style={{ position: "absolute", right: 96, top: 84 }} />

      <div style={{ position: "absolute", left: 96, top: 230, width: 860, display: "flex", flexDirection: "column", gap: 20 }}>
        <Switch label="Daily-loss stop" sub={`halt ${lim.daily_loss_halt_pct ?? -1.5}% · flatten ${lim.daily_loss_flatten_pct ?? -2}%`} on delay={10} />
        <Switch label="VIX level" sub="VIX > 30 → LOCKDOWN" on flipAt={FLIP} delay={22} />
        <Switch label="VIX shock" sub="day-change ≥ 25% → LOCKDOWN" on delay={34} />
        <Switch label="Data gap" sub="missing data → fail-closed" on delay={46} />
      </div>

      <div style={{ position: "absolute", left: 1020, top: 230, width: 804 }}>
        <PanelFrame title="Exposure limits (active risk tier)" delay={60} style={{ height: 330 }}>
          <div style={{ padding: "22px 28px" }}>
            <BarMeter label="single name (absolute / competition cap)" value={lim.single_notional_absolute_pct ?? 38} max={50} display={`${lim.single_notional_absolute_pct ?? 38}% / ${lim.single_notional_competition_cap_pct ?? 40}%`} delay={80} />
            <BarMeter label="portfolio heat (risk-to-stops)" value={lim.portfolio_heat_max_pct ?? 6} max={10} display={`${lim.portfolio_heat_max_pct ?? 6}%`} delay={100} />
            <BarMeter label="gross · intraday / overnight" value={120} max={150} display="120% / 60%" delay={120} />
          </div>
        </PanelFrame>
        <div style={{ display: "flex", alignItems: "center", gap: 26, marginTop: 30, opacity: easeOut((frame - 60) / 18) }}>
          <span style={{ fontSize: 26, color: C.dim }}>posture</span>
          {locked ? <RegimeBadge posture="LOCKDOWN" delay={FLIP + 12} size={26} /> : <RegimeBadge posture="FULL" delay={0} size={26} />}
          {locked ? <Chip text="EXITS ONLY · POSITIONS FLATTEN" color={C.blue} /> : null}
        </div>
      </div>

      <LowerThird from={10} to={145} text="Position limits, heat caps and drawdown responses bind every order." sub="Values shown are the active risk-on tier, from the deployed policy." />
      <LowerThird from={155} to={355} text="A VIX spike flips the desk to LOCKDOWN: exits only, positions flatten." sub="Simulation — the same breakers run live, even in the competition's risk-on overlay." />
    </GridBg>
  );
};