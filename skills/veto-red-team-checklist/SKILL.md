---
name: veto-red-team-checklist
description: Prosecute VETO proposals using dated catalysts, structural invalidation and six red flags. Use for KEEP, DOWNSIZE or VETO review and thesis-intact checks, never trade approval or sizing increases.
---
# VETO red-team checklist

Read the proposal and its dated evidence. Test earnings_within_2d, extended, crowded,
adverse_flow, sector_weak and stale_catalyst. Treat two or more confirmed flags as a risk flag.
Question structural stop validity, friction-adjusted reward/risk and overnight gap exposure.
Use scripts/fastjudge.py with JSON state/questions; retain abstentions rather than filling missing facts.
For thesis_intact below 0.35, recommend tightening or exit, never additional exposure.
Return compact JSON: proposal_id, decision KEEP/DOWNSIZE/VETO, downsize_factor <=1, reasons,
red_flags, confidence and backend. KEEP means no additional veto, not authority to execute.
For preclear batches include the supplied intent id in each native JSON row. Never replace decision,
reasons or downsize_factor with verdict/qty/reason, and never ask the coordinator to calculate missing fields.
Missing evidence means HOLD/VETO. Never approve, originate or upsize a trade.

Run `python3 runtime/scripts/fastjudge.py --self-check --policy runtime/config/policy.yaml` for the
bundled standalone check. Use Jev only when TYPESAFE_API_KEY is available through the environment;
never read or print token files. Limit external calls to two seconds; log calls in the canonical
runs directory. Never place, modify or cancel an order, or access live/crypto/futures APIs.
