# VETO — Submission write-up

> WINDOW CLOSED — LAST SEALED BROKER OBSERVATION; POST-CLOSE VERIFICATION UNAVAILABLE
> Generated from `submission/metrics.json` at 2026-11-28T16:34:20+00:00 by `scripts/submission_render.py`.
> Broker observation: 2026-11-25T19:10:25.518149+00:00. Window close: 2026-11-27T18:00:00+00:00.
> Post-close broker verification: **no**. Drafts are not submissions and are not uploaded automatically.

**Moomoo x Qoder AI Paper Trading Agent Challenge** · account **5830147** · US stocks/ETFs · paper only.
Development/trading window: Nov 17–28, 2026 (SGT); last US session Nov 27, closes 13:00 ET / Nov 28 02:00 SGT.
Submission deadline: **Nov 30, 2026 at 23:59 SGT**. Swing cutoff Nov 25 15:45 ET; half-day flatten target Nov 27 12:45 ET.

Source HEAD: `4c06cc6`; working-tree changes included in the draft: **True**.
Cloud coordinator metadata: source `3231a7f`, policy `v1.6`, stage `2`.
Reported cloud source content hash: `1d540f22354d7d88de6fd6fcce618cac4edbb426009093034d00fddef7abb55f`.
Metadata is evidence of what the coordinator advertises, not a complete byte-for-byte deployment verification.

## Executive summary

VETO is a deterministic paper-trading desk with an adversarial AI review layer. Python generates signals,
calculates indicators and size, and enforces twenty risk rules. Chart and flow agents receive disjoint
inputs; a different-model red team can veto or reduce eligible ORB risk, never originate or increase it.
Only the guard owns order-writing tools. Other sleeves remain deterministic rather than paying for model
review on every tick. Qoder Cloud orchestrates the desk; a read-only cockpit exposes broker observations,
modeled counterfactuals, gate records and measured credit usage.

The last sealed competition equity observation is **$99,921.38**, with **4 filled history orders**,
**2 closed round trips**, **2 distinct filled tickers** and **-0.08%**
return from the $100,000 start. The broker snapshot is dated **2026-11-25T19:10:25.518149+00:00**; it is
not a post-close verification, so the result remains provisional.
Remaining flat avoided market exposure, but operational blockers also suppressed entries; we do not attribute all
no-trade outcomes to a successful strategy. Backtest evidence, practice plumbing and live account results are kept
separate. The reusable contribution is an auditable, fail-closed workflow.

| Measure | Observed value / scope |
|---|---|
| Evidence status | CLOSED WINDOW UNVERIFIED; post-close verified: no |
| Competition equity | $99,921.38; last sealed observation |
| Net account P&L | -$78.63 |
| Return since $100,000 start | -0.08% |
| Observed-poll max drawdown | -0.10%; gaps may hide intraday lows |
| Annualized daily Sharpe | UNAVAILABLE / undefined; unavailable: incomplete session-close observations |
| Return / absolute max drawdown | -0.82 |
| SPY open-to-close price benchmark | -1.31%; 2026-11-17 open 738.39 → 2026-11-27 close 728.68 |
| Veto minus SPY | +1.24 percentage points; indicative only; evidence timestamps differ |
| Filled history orders / distinct symbols | 4 / 2 (BMY, TEAM) |
| Closed round trips | 2 |
| Closed-trade filled-price P&L | -$74.65; excludes fees/other account effects |
| Three-ticker requirement | **NOT MET** — 2 of 3 required |
| Open positions | 0 |
| Completed calendar sessions | 8 of 8 |
| Observed broker equity points | 374; not a continuous tick curve |
| Measured cloud credits, lower bound | 1003.59; unique-session union, not account-wide billing |

## 1. Strategy & risk design — 30%

### Signals and allocation

Participation is earned by a valid setup, not forced to meet a trade quota. The universe includes 172
large-cap ORB candidates, liquid leaders and ETFs, with a separate IPO probation rule.

| Sleeve | Rule-based setup | Weight | Evidence / limitation |
|---|---|---:|---|
| A | 15-minute opening range; RVOL ≥1.2; closed first post-range bar; top four triggers | 0.5 | K2 wide-universe OOS has only eight clustered days; K3 changes eligibility |
| B | Index intraday momentum | 0 | Negative OOS; disabled |
| C | EMA/trend-ranked swing, ATR stop, 2–5 days | 0.5 | Conservative gap-adjusted fills; survivor bias remains |
| D | Post-earnings drift | 1 | Event-dependent, not validated by a comparable backtest |
| E | Rank 16 ETFs; top three above SMA100; volatility-targeted basket | 1 | K1; trend failure goes to cash |
| F | VWAP mean reversion research | 0 | K4: zero OOS trades across eighteen sessions; rejected |

The core-beta allocation is a separate deterministic policy branch, not a validated additional alpha sleeve.
The v1.6 competition overlay forces FULL posture unless a circuit breaker fires. Frozen backtests strip
this overlay, so their returns are **not** a backtest of the live v1.6 configuration.

### Deterministic controls

`scripts/risk_gate.py` evaluates R1–R20 for each proposal: pinned account/asset class, price and capitalisation,
single-name concentration, diversification, order and position counts, stop risk, heat, gross exposure,
daily loss, drawdown, losing streak, session/calendar, real and fresh evidence, mandatory stop, no averaging
down or stopped-name re-entry, leveraged-product restrictions, modeled friction, and fill verification.

- Internal single-name ceiling 20%; 38% buffer against the competition's 40% limit; sleeve-specific caps can be tighter.
- Risk-on tier: heat ≤6%; halt new entries at −1.5% day loss, flatten at −2%; earn-the-size begins at half trade risk.
- Peak-equity drawdown: −3% halves size; −5% blocks entries and requires review. No claim of guaranteed loss limits.
- Count limits: 60 soft / 180 internal / 200 competition executed orders per day; at most twelve internal open positions.
- Gross ceilings 120% intraday / 60% overnight, with cash/margin checks; no live-securities, crypto, futures or options path.
- Intraday flatten 15:50 ET; C/E flat by Nov 25 15:45 ET; all managed holdings flat before the Nov 27 half-day close.
- Reducing exits are not stranded by entry caps: only R1 identity/asset safety and R20 verified-fill rules bind.
- Broker supports market/limit orders, not resting stops. Soft stops are polled on the scheduler cadence, which may stretch
  when a tick is slow or the platform stalls. They do **not** guarantee execution at the modeled stop price.

### Pre-registration and honest exceptions

Protocol `734d4e3` and K1–K4 addenda record hypotheses before their designated runs; fixed weight rules reject
negative or absent evidence. C's conservative fill-model choice was made after seeing both models; E's first
harness run was invalid because dropped holdings were not sold, was disclosed, corrected and rerun. Later
eligibility/posture changes are documented, not concealed as part of the original freeze. This is disciplined
research with disclosed exceptions, **not** an untouched strategy across the entire development period.

The slides specify at least three distinct tickers, while the handbook rules tab does not. The observed account has
**2 distinct filled tickers (BMY, TEAM)**, so the
three-ticker requirement is **not met**. This is a real competition limitation, not a
formatting issue. We do not claim it has been met and do not bypass risk controls to manufacture trades.

## 2. Qoder & Qoder Cloud Agent usage — 30%

### Separation of duties

| Cloud role | Input / authority |
|---|---|
| Desk chief | Coordinates phases and ledger writes; no order tools |
| Chart analyst | Price/volume/levels only; veto/downsize ORB intents |
| Flow analyst | News, sentiment, flow and calendar; no chart/order tools |
| Red team | Proposal plus both outputs, different model family; kill/downsize only |
| Red-team challenger | Logging/scoring only; cannot change committee decisions |
| Guard | Sole paper order-writing path; rechecks gate and verifies broker fills |

The committee combination is code, not majority voting. Missing/malformed outputs or disagreement hold
risk; a no-view flow case can be half-sized. Committee review is configured for **sleeve A**; C/E/core-beta
entries do not require invented analyst approvals. Postmortem is a phase and reusable skill, not a seventh
trade-deciding agent.

Stage 2 routes eligible gate-clean proposals to the guard without routine human approval. Exceptions remain
fail-closed and visible. The single autopilot schedule ticks every five minutes during ET weekdays and dispatches
premarket, preclear, ORB, monitor, swing, stops, flatten and postmortem; the other schedules stay manual.
The guard is delegated, not independently scheduled.

### Observability, cost and reuse

The Next.js cockpit on port 3100 distinguishes broker equity observations from local scenario curves and
rehearsal data. It shows positions, policy, gate flags, scorecards, attributed dollars/R where available,
and the local launch/test ledger's measured credits. Historical scenario panels can be stale; they are
not the cloud's complete live ledger. A local poller reuses the autopilot's own broker tool-result events
and seals account snapshots without extra broker calls or cloud runs.

This evidence export captures **766 schedule runs**:
569 completed, 184 failed, 13 skipped,
including development/manual runs before the competition. They are not all trades or successful reviews.

Credit scope: **157.93** credits in the local ledger, plus **845.66**
additional metered scheduled-session credits, for a **1003.59 measured lower bound**.
Sessions are deduplicated by their maximum cumulative usage; unlisted delegated sessions can be missing.
The older 159.2 figure was a partial ledger sum, never a valid claim of whole-project cost. The organisers'
3,313-versus-1.5 example motivated delegation; it is **not** VETO's measured per-cycle savings.

Six content-hashed skill ZIPs package the signal engine, risk gate, regime radar, order guard, adversarial
checklist and postmortem workflow. Templates and per-role permissions are source-controlled. Runnable
code, skills, test fixtures, evidence and the visual deliverables are included in the draft bundle.

## 3. Risk-adjusted return — 25%

### Competition observations and limitations

The broker history is authoritative for equity/fills, but observation gaps are not interpolated. The
recorded cockpit can show one more point than the raw poll count because it appends the current sealed
snapshot; this is not an additional broker poll. Missing session-close observations: **2026-11-17, 2026-11-25, 2026-11-27**. Daily Sharpe is unavailable when daily coverage is incomplete,
or undefined when returns have zero variance. We never invent a Sharpe for a flat cash account. Poll-based
drawdown can understate true intraday drawdown. No reliable closed-trade win rate or sleeve R statistics
are claimed without verified fills and attribution.

SPY is a separate unadjusted price benchmark from saved Yahoo daily bars: buy at the Nov 17 open and mark
at the latest completed session close, on fractional $100k notional without fees or dividends.
SPY is marked through the latest completed session in the saved bars; Veto equity is the last sealed broker observation. Timestamps differ, so the difference is indicative, not a verified final alpha estimate. A cash-versus-market difference is not proof that the veto layer generated alpha.
Local shadow/agent-veto paths are modeled scenarios, not fillable portfolio returns; their dated attribution files
are provided without presenting them as final outcomes.

### Historical research, not competition returns

`backtest/combined_v13_results.json`: common sixty sessions approximately −0.15% vs SPY −3.13%; its OOS
portion approximately +0.62% vs −4.29%, Sharpe 1.005. Long C+E window drawdown approximately −7.88% vs
SPY −33.7%. These windows/configurations differ from live v1.6; short samples, survivor bias, gap/slippage
assumptions and unavailable true resting stops limit inference. The deck/video label them BACKTEST.

### What worked, what failed, and why

- **Worked:** deterministic permissions and fill checks keep submitted quantities distinct from filled quantities;
  disjoint analyst inputs and different-family red-team review constrain ORB judgment; research can reject a sleeve.
- **Failed:** sleeve B had negative OOS expectancy; sleeve F never triggered OOS. Both remain disabled.
- **Operational failures:** a preclear-document incompatibility incorrectly held unrelated sleeve entries;
  `8f7f59a` scoped the global hold to identity mismatch. A roughly fifty-second historical-data load exhausted
  the sixty-second fresh-quote budget; `a5a5122` moved preparation before live reads and made freshness-only
  holds retryable. `3231a7f` routed stage-2 gate-clean proposals to the guard rather than awaiting human approval.
- **Reliability lesson:** the Nov 20 scheduler stalled and later self-recovered. `03a6412` adds a silent-scheduler
  alert and persistent local watcher. Detection improves visibility, not guaranteed stop execution.
- **Honesty:** 4 filled history orders across 2 tickers establish that the order path executed,
  but the sample is too small to establish reliability or satisfy the three-ticker requirement. The last sealed broker
  observation is 2026-11-25T19:10:25.518149+00:00; without a post-close snapshot, final post-close performance remains unverified.

## 4. Reusability & documentation — 15%

Deliverables: editable ten-slide deck (`submission/veto-submission-deck.pptx`), 90-second, eleven-chapter
captioned Remotion video (`video/out/explanation.mp4`), this write-up, evidence with hashes, and the runnable
package (`submission/veto-submission-draft.zip`). Light cockpit palette, native data-driven illustrations and locally
synthesized music; no voiceover or cockpit screen recordings.

Safe local entry points (no credentials or orders):

```bash
python3.11 -m pip install -r requirements.txt
python3.11 scripts/risk_gate.py --print-config
python3.11 -m pytest tests/test_risk_gate.py tests/test_committee.py tests/test_submission_export.py -q
npm ci
npm run dev -- --port 3100
```

The bundle's policy is disabled and unpinned; the original live policy is retained separately as evidence.
`cycle.py --dry-run` can still write local ledgers; `--offline` uses labeled synthetic rehearsal data, never
submission results. Run experiments only in an extracted copy. Cloud release needs the user's own QCA/Moomoo
credentials and explicit authorization; no credentials are bundled. Do not activate the supplied account.

Validation: Full suite: 894 passed in 26.69s. Focused bundle suite: 133 passed. Raw summaries are included.

Refresh locally with `python3.11 scripts/submission_refresh.py --offline`; add `--render-video` to render the
demo. Online refresh reads cloud usage and Yahoo bars without starting cloud runs. After the close, `--final` requires post-close sealed broker data,
a flat competition account and SPY bars through Nov 27; the date alone cannot promote a draft to final. Without that evidence,
the exporter records `closed_window_unverified` and keeps the result provisional.
Re-record the cockpit, refresh video snapshots, render video/stills and update deck results before uploading.

## 5. Evidence index

- `submission/metrics.json` — metrics, provenance, scope, compliance status and missing-data caveats.
- `submission/evidence/broker-snapshot/` — sealed raw funds, positions and complete order history, pinned account.
- `submission/evidence/equity-history.csv` — observed broker polls only.
- `submission/evidence/fills.csv` — native broker history fields, cumulative fills per order; header-only if no fills.
- `submission/evidence/test-summary.json` — full and focused local test results when recorded.
- `submission/evidence/decision-log.cloud.jsonl` and `cloud-runs.json` — real schedule verdicts/errors, preserving raw
  payload where structured parsing fails; model output is evidence of what was said, not proof of execution.
- `submission/evidence/decision-log.local.jsonl` — local records, including pre-window/rehearsal/synthetic records;
  inspect their labels. Do not combine these into competition trade counts.
- `submission/evidence/cloud-usage.json` — maximum cumulative session usage events; billing lower-bound scope above.
- `submission/evidence/cloud-release.json` — coordinator-reported source metadata, read-only.
- `submission/evidence/spy-daily-bars.json` — benchmark source bars and capture time.
- `submission/evidence/MANIFEST.sha256.json` — SHA-256 hashes, excludes itself.
- `backtest/*_results.json`, `docs/protocol-addendum-K*.md`, `docs/backtest-protocol.md` — frozen research and disclosures.
- `state/scorecards.json`, `state/attribution.json`, `runs/2026-11-17/attribution.json` — dated local analysis, not final
  cloud performance attribution.

No final performance is fabricated, no practice P&L is mixed into competition results, and no upload is implied.
