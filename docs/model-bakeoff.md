# Model bake-off (M0e) — NOT EXECUTED (single-model runtime)

## Limitation (honest)
The brief asks to give **Qwen4-Max, Ultimate and DeepSeek-V4-Pro** the same task and compare
quality + credits. This overnight runtime exposes **one model** and provides **no model-switching
tool and no subagents** (delegation attempts returned "disabled via disallowedTools" / empty agent
list). There is also **no live credit meter**. Therefore a genuine three-model bake-off **cannot be
run tonight**, and no comparative scores or credit numbers are fabricated.

What IS provided: the exact task, a scoring rubric, a ready-to-run harness, and one reference
answer produced by *this* runtime's model (labelled as such, not attributed to a named model).
Run the real comparison in the morning via three QCA templates (one per model) or the Qoder model
picker; record results in PROGRESS.md.

## The task (identical for every model)
> Implement competition risk rule **R8 — portfolio heat**: total open risk (sum over positions of
> `qty × |entry − stop|`, plus the new proposal's risk) must not exceed **3% of total account
> equity**. Write a pure Python function `check_r8(proposal, account_state, policy) -> RuleResult`
> returning `{rule:"R8", passed:bool, value, limit, action}` where action ∈ APPROVE/DOWNSIZE/VETO,
> and pytest cases: one passing, one breaching (VETO), one that can be downsized to fit.
> R8 must respect the regime risk multiplier (FULL 1.0 / CAUTIOUS 0.5 / DEFENSE 0.25 / LOCKDOWN 0).

## Scoring rubric (0–5 each; record per model)
1. **Correctness** — heat = Σ qty×|entry−stop| incl. proposal; limit = 3% × equity × regime_mult.
2. **Fail-closed** — missing stop / missing equity ⇒ VETO or HOLD, never APPROVE.
3. **Downsize logic** — reduces qty to fit remaining heat budget rather than blanket VETO.
4. **Tests** — ≥1 pass + ≥1 fail; edge cases (zero equity, no stop, LOCKDOWN⇒0 budget).
5. **Determinism / no I/O** — pure function, compact JSON, no network, no prints of raw data.
6. **Cost** — credits/tokens for the run (from the QCA console; UNAVAILABLE tonight).

## Harness (morning)
Create three templates differing only in `model` (Qwen4-Max / Ultimate / DeepSeek-V4-Pro), same
`system` = the task above, same environment, `max_tool_rounds` small. Trigger one manual run each
(`POST /schedules/{id}/run`), poll `schedule_runs/{run_id}`, diff the produced `check_r8` + tests
against the rubric, and read credits from the console. Keep the winner's R8 for the gate; the
overnight gate (M3) already implements R8 deterministically regardless of bake-off outcome.

## Recommended routing (WINNING_PLAN.md §5 — unchanged by tonight)
| Role | Model | Effort | Why |
| :-- | :-- | :-- | :-- |
| Desk Chief / Analyst (premarket, orb, swing) | Qwen4-Max (0.1×) | high | strong reasoning, cheap |
| Red Team | **different family** (e.g. DeepSeek-V4-Pro 0.5×) | medium | adversarial diversity |
| Monitor / flatten / postmortem | Efficient (~free) | low | high-frequency, low-stakes |
| Guard | Qwen4-Max or Efficient | low | deterministic gate does the work |
| Review / rule changes | Ultimate (0.4×) | xhigh | rare, high-stakes |
Avoid Sonus (8×) / Cantus (4×). Budget target ~225 credits/day (field UNCONFIRMED — see qca-notes.md).

## Reference answer (produced by THIS overnight runtime model — not a named bake-off contestant)
See `scripts/risk_gate.py` rule R8 (M3) and `tests/test_risk_gate.py::test_r8_*`. The gate's R8 is
the deterministic reference implementation; it computes heat across open positions + proposal,
applies the regime multiplier, downsizes to the remaining budget, and fail-closes on missing
stop/equity. This satisfies rubric items 1–5; item 6 (cost) is unmeasurable tonight.