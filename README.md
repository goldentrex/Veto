# VETO // Adversarial AI Trading Desk & Risk Cockpit

**Moomoo x Qoder AI Trading Agent Challenge (Nov 16 – Dec 8, 2026)**  
*Tagline: "An autonomous trading desk where specialist agents pitch trades—and a ruthless Short-Seller Prosecutor & Chief Risk Officer try to kill them."*

---

## 1. Architecture & Judging Rubric Alignment

| Hackathon Criterion | Weight | VETO Implementation |
| :--- | :--- | :--- |
| **Qoder & Cloud Agent Usage** | **30%** | 3-Agent Adversarial Courtroom Pipeline (`alpha-proposer` $\rightarrow$ `thesis-prosecutor` $\rightarrow$ `cro-governor`) + 4 modular `.qoder/skills/` + scheduled post-mortem auditor. |
| **Strategy & Risk Design** | **30%** | Zero-Candlestick **Thesis Invalidation Telemetry Cards**: every active position is bound to 3 explicit Moomoo MCP invalidation conditions + Hard 1.5x ATR stops + Master Circuit Breaker. |
| **Risk-Adjusted Return** | **25%** | Dynamic regime risk scaling (`1.0x`, `0.75x`, `0.50x`, `0.00x`) + Cross-market US (`NASDAQ`) and Singapore (`SGX`) allocation + **Counterfactual Shadow Veto Ledger**. |
| **Reusability & Documentation** | **15%** | Strict JSON contract (`public/data/cockpit_state.json`), 4 portable Qoder `SKILL.md` specifications, and one-click Daily Markdown Slide Exporter. |

---

## 2. Pre-Monday Files & JSON Contracts

- **JSON Contracts (Ready for Qoder on Monday Nov 16)**:
  - `public/data/cockpit_state.json` — Master state contract driving all 4 cockpit quadrants.
  - `public/data/events.json` — Black Swan Chaos Stress-Test scenarios (`FLASH_CRASH_QQQ`, `EARNINGS_GUIDANCE_MISS`, `LIQUIDITY_FREEZE_SGX`).
  - `src/types/veto.ts` — Full TypeScript schema definitions.
  - `src/app/api/cockpit/route.ts` — Next.js API endpoint serving the JSON contract.
- **UI Components**:
  - `src/components/TopArmoryBar.tsx` — Drawdown Armory, Regime Radar badge, Master Kill-Switch, and Black Swan Chaos Injector buttons.
  - `src/components/AdversarialCourtroomPanel.tsx` — Live Bull vs. Prosecutor vs. CRO debate stream with Moomoo MCP evidence badges.
  - `src/components/ThesisTelemetryPanel.tsx` — Zero-chart open position telemetry cards with 3 live health bars and surgical thesis-break controls.
  - `src/components/VetoGraveyardAndSkillsPanel.tsx` — Shadow Veto Ledger (Counterfactual Capital Saved), 4 Qoder Skill specs, and Daily Slide Deck Exporter.

---

## 3. Running Locally

```bash
npm install
npm run dev
```

Open `http://localhost:3000` to explore the cockpit, trigger the **Black Swan Chaos Injector** stress tests, or simulate a new live agent pitch.
