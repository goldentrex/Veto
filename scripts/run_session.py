#!/usr/bin/env python3.11
"""T1/T2: the local session runner. One plain Python process, real clock, no MCP, no LLM, zero credits.

  python3.11 scripts/run_session.py --mode shadow                     # tonight, real clock
  python3.11 scripts/run_session.py --mode shadow --dry-clock 2026-11-13   # fast replay of a past session
  python3.11 scripts/run_session.py --mode practice                   # 1-share SPY/QQQ via the order bridge
  python3.11 scripts/run_session.py --mode practice --practice-size competition
                                                                    # policy size on $100k notional, any symbol
  python3.11 scripts/run_session.py --stop                            # clean stop (within 30 s)

Shadow: real data, real gate, full decision ledger, shadow book + marks, scorecards, lessons, cockpit
heartbeat. Committee reviews are NOT performed: intents are annotated NOT_REVIEWED(shadow) and a trigger
without reviews is logged WOULD_HAVE_ARMED + a shadow-book row, separated from reviewed intents.
Nothing is ever sent (dry_run + trading_enabled false + placeholder account + no bridge in shadow).
Practice: the same loop with the rehearsal overlay (practice 5297175; default 1 share SPY/QQQ, or
--practice-size competition for policy sizing on a fixed $100,000 notional equity, conservative tier,
0.5x earn-step, any universe symbol); the only step that needs a Qoder task is the order bridge
(docs/tonight-runbook.md). An intent the bridge does not answer within 60 s is logged BRIDGE_TIMEOUT,
cancelled in the ledger and degraded to a shadow row.

Survives data errors and missed ticks (log, continue); refuses to start twice (pid lock file); writes
state/session_heartbeat.json for the cockpit; exits by itself after the 16:10 ET postmortem; keeps the
laptop awake via `caffeinate -w <pid>` on macOS. Detached launch (independent of any Qoder task):

  nohup python3.11 scripts/run_session.py --mode shadow >> runs/session.log 2>&1 & disown
"""
from __future__ import annotations
import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cycle                                    # noqa: E402
import risk_gate                                # noqa: E402
import sentinel                                 # noqa: E402
from veto import calendar as vcal               # noqa: E402
from veto import execution, ledger, shadow      # noqa: E402
from veto import preclear as vpre               # noqa: E402

PHASE_ORDER = ["stops", "premarket", "preclear", "orb", "monitor", "swing", "flatten", "postmortem"]
MISSED_TICK_GRACE_S = 600        # a tick more than 10 min late is logged MISSED_TICK, not run stale
IDLE_CYCLE_S = 300               # at least one cycle every 5 min even outside scheduled ticks
HEARTBEAT_S = 30
BRIDGE_TIMEOUT_S = 60
SHADOW_ACCOUNT = "SHADOW_PLACEHOLDER"


def _min(hm):
    h, m = str(hm).split(":")[:2]
    return int(h) * 60 + int(m)


def _hm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def policy_id(path, key):
    return str((yaml.safe_load(Path(path).read_text()).get("accounts") or {})[key])


def semis_print_day(et_date, cal):
    return any(str(e.get("date")) == str(et_date) and e.get("rule") == "semis_zero_by_1545"
               for e in cal.get("events") or [])


def session_ticks(et_date, cal):
    """[(et_hhmm, phase, kwargs)] for one ET date, in execution order. Mirrors config/calendar.yaml."""
    half = vcal.half_day(et_date, cal)
    ticks = [("09:15", "premarket", {}), ("09:36", "preclear", {}), ("09:51", "orb", {})]
    last_stop = _min(half.get("flat_by_et", "12:45")) if half else _min("15:55")
    ticks += [(_hm(t), "stops", {}) for t in range(9 * 60, last_stop + 1, 5)]
    mon_end = last_stop - 15 if half else _min("15:30")
    ticks += [(_hm(t), "monitor", {}) for t in range(10 * 60, mon_end + 1, 30)]
    if half:
        ticks.append((half.get("flat_by_et", "12:45"), "flatten", {"flatten_scope": "all"}))
    else:
        ticks.append(("15:30", "swing", {}))
        if semis_print_day(et_date, cal):
            ticks.append(("15:45", "flatten", {}))     # semis zero before the NVDA print
        ticks += [("15:50", "flatten", {}), ("15:55", "flatten", {})]
    ticks.append(("16:10", "postmortem", {}))
    ticks.sort(key=lambda x: (_min(x[0]), PHASE_ORDER.index(x[1])))
    return ticks


def tick_dt(et_date, hm):
    return datetime.fromisoformat(f"{et_date}T{hm}:00").replace(tzinfo=vcal.ET)


class Runner:
    def __init__(self, args):
        self.args = args
        self.mode = args.mode
        self.practice_size = getattr(args, "practice_size", "one-share") or "one-share"
        self.dry = args.dry_clock is not None
        self.label = "SHADOW_REPLAY" if self.dry else ("SHADOW" if self.mode == "shadow" else "PRACTICE_LOCAL")
        self.cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
        self.universe = yaml.safe_load((ROOT / "config" / "universe.yaml").read_text())
        self.errors = 0
        self.cycles = 0
        self.stop_flag = False
        self.bridge_requested = set()
        self.last_sentinel_ts = 0.0
        self.started_ts = time.time()
        if self.dry:
            self.et_date = str(args.dry_clock)[:10]
            self.root = Path(args.out) if args.out else ROOT / "runs" / f"replay-session-{self.et_date}"
            self.root.mkdir(parents=True, exist_ok=True)
            # drop only this replay's own artifacts so reruns are reproducible
            (self.root / "state" / "preclear" / f"{self.et_date}-shadow.json").unlink(missing_ok=True)
            (self.root / "state" / "shadow_orders.json").unlink(missing_ok=True)
            if (self.root / "runs").exists():
                shutil.rmtree(self.root / "runs")
            ledger.ROOT = self.root
            # past sessions sit before the competition window; replay them as if in-window (labelled)
            self._orig_build_state = cycle.build_state

            def _replay_build_state(*a, **k):
                state, cs = self._orig_build_state(*a, **k)
                cs["outside_window"] = state["outside_window"] = False
                return state, cs
            cycle.build_state = _replay_build_state
        else:
            self.root = ROOT
            self.et_date = vcal.to_et(datetime.now(timezone.utc)).date().isoformat()
        self.state_dir = self.root / "state"
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.lock_path = self.state_dir / "session.lock"
        self.stop_path = self.state_dir / "session.stop"
        self.heartbeat_path = self.state_dir / "session_heartbeat.json"
        if self.mode == "shadow":
            pol = risk_gate.load_policy()
            pol["accounts"] = {**pol["accounts"], "competition_id": SHADOW_ACCOUNT}
            pol["trading_enabled"] = False
            self.policy_path = self.state_dir / "shadow_policy.yaml"
            self.policy_path.write_text(yaml.safe_dump(pol))
            acct = json.loads((ROOT / "state" / "account.json").read_text())
            acct["account_id"] = SHADOW_ACCOUNT
            self.account_path = self.state_dir / "shadow_account.json"
            self.account_path.write_text(json.dumps(acct))
            self.orders_path = self.state_dir / "shadow_orders.json"
            self.stops_path = self.state_dir / "shadow_stops.json"
            if not self.stops_path.exists():
                self.stops_path.write_text("[]")
            self.preclear_path = self.state_dir / "preclear" / f"{self.et_date}-shadow.json"
        else:
            self.policy_path = ROOT / "config" / "policy.yaml"
            self.account_path = ROOT / "state" / "account.json"
            self.orders_path = execution.ORDERS_PATH
            self.stops_path = None
            self.preclear_path = self.state_dir / "preclear" / f"{self.et_date}-practice-{policy_id(self.policy_path, 'practice_id')}.json"
        self.ticks = session_ticks(self.et_date, self.cal)
        if self.mode == "practice" and not vcal.half_day(self.et_date, self.cal):
            self.ticks = [(hm, ph, {**kw, "flatten_scope": "all"} if ph == "flatten" and hm == "15:55" else kw)
                          for hm, ph, kw in self.ticks]
        self.tick_idx = 0
        self.last_tick = None
        self.last_action = None
        self.next_tick = None

    # -- lifecycle ---------------------------------------------------------
    def acquire_lock(self):
        if self.lock_path.exists():
            try:
                old = json.loads(self.lock_path.read_text())
                os.kill(int(old["pid"]), 0)
                return {"status": "ALREADY_RUNNING", "pid": old["pid"], "mode": old.get("mode")}
            except (ProcessLookupError, ValueError, KeyError, json.JSONDecodeError):
                ledger.append(ledger.decision("session", "STALE_LOCK_TAKEN",
                                              reason="previous runner pid is gone; taking over the lock"))
            except PermissionError:
                return {"status": "ALREADY_RUNNING", "pid": json.loads(self.lock_path.read_text()).get("pid")}
        self.lock_path.write_text(json.dumps({"pid": os.getpid(), "mode": self.mode, "label": self.label,
                                              "started_ts": time.time()}))
        self.stop_path.unlink(missing_ok=True)
        return None

    def release(self, status):
        self.heartbeat(status)
        self.lock_path.unlink(missing_ok=True)
        self.stop_path.unlink(missing_ok=True)
        if self.dry:
            cycle.build_state = self._orig_build_state
            ledger.ROOT = ROOT

    def stop_requested(self):
        return self.stop_flag or self.stop_path.exists()

    def heartbeat(self, status="RUNNING"):
        now = datetime.now(timezone.utc)
        doc = {"pid": os.getpid(), "mode": self.mode, "label": self.label, "status": status,
               "started_ts": self.started_ts, "updated_ts": time.time(),
               "now_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "now_et": vcal.to_et(now).strftime("%Y-%m-%d %H:%M:%S"),
               "et_date": self.et_date, "cycles": self.cycles, "errors": self.errors,
               "last_tick": self.last_tick, "last_action": self.last_action, "next_tick": self.next_tick,
               "credits": 0, "dry_clock": self.dry,
               "practice_size": self.practice_size if self.mode == "practice" else None,
               "note": "local runner: no MCP, no LLM, zero credits" +
                       ("; fast replay of a past session" if self.dry else "")}
        self.heartbeat_path.write_text(json.dumps(doc, indent=1))

    def keep_awake(self):
        if self.dry or sys.platform != "darwin" or not shutil.which("caffeinate"):
            return
        subprocess.Popen(["caffeinate", "-dims", "-w", str(os.getpid())],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # -- one cycle ---------------------------------------------------------
    def run_tick(self, phase, now, kw):
        date = now.astimezone(timezone.utc).strftime("%Y-%m-%d")
        self.last_tick = {"phase": phase, "et": vcal.to_et(now).strftime("%H:%M"), "ts": time.time()}
        ns = argparse.Namespace(
            phase=phase, now=now.isoformat(), offline=False, dry_run=True,
            account_state=str(self.account_path), policy=str(self.policy_path),
            moomoo_dir=None, reporting=None, day1_end=False,
            orders=str(self.orders_path), label=self.label, accounts=None,
            broker=None, flatten_scope=kw.get("flatten_scope", "intraday"), quotes=None,
            preclear_file=str(self.preclear_path) if self.preclear_path else None,
            stops_file=str(self.stops_path) if self.stops_path else None,
            rehearsal=self.mode == "practice", practice_size=self.practice_size, probe=None)
        if self.mode == "practice" and phase == "premarket":
            af = ROOT / "state" / "accounts_list.json"
            if af.exists() and time.time() - af.stat().st_mtime < 3600:
                ns.accounts = str(af)
        if self.mode == "practice":
            bdir = ROOT / "state" / "broker"
            if (bdir / "positions.json").exists() and (bdir / "orders.json").exists():
                ns.broker = str(bdir)
        try:
            out = cycle.run_phase(ns)
            self.cycles += 1
            self.last_action = out.get("action")
            ledger.append(ledger.decision("session", "CYCLE_OK", reason=f"{phase} -> {out.get('action')}",
                                          extra={"label": self.label, "phase": phase,
                                                 "n_proposals": out.get("n_proposals"),
                                                 "skip_reason": out.get("skip_reason"),
                                                 "synthetic_data": out.get("synthetic_data")}), date=date)
        except Exception as e:                      # a data error or bad tick must never kill the session
            self.errors += 1
            self.last_action = "CYCLE_ERROR"
            ledger.append(ledger.decision("session", "CYCLE_ERROR", reason=f"{phase}: {str(e)[:300]}",
                                          extra={"label": self.label, "phase": phase}), date=date)
            return
        if self.mode == "shadow":
            if phase == "preclear":
                self.annotate_not_reviewed(date)
            if phase in ("orb", "stops", "monitor"):
                self.log_would_have_armed(phase, date)
            if phase == "premarket":
                ledger.append(ledger.decision("session", "ACCOUNTS_PREFLIGHT_SKIPPED",
                                              reason="shadow mode: no broker needed; competition discovery is the "
                                                     "cloud/user preflight, not this runner",
                                              extra={"label": self.label}), date=date)
        else:
            self.bridge_wait(date)
        if not self.dry:
            self.sentinel_observe(now, date)

    # -- shadow committee stand-down ---------------------------------------
    def annotate_not_reviewed(self, date):
        doc = vpre.load(self.preclear_path)
        if not doc:
            return
        for it in doc.get("intents", []):
            it["shadow_review"] = "NOT_REVIEWED(shadow)"
        vpre.save(self.preclear_path, doc)
        ledger.append(ledger.decision("preclear", "NOT_REVIEWED",
                                      reason="shadow mode: no model in the loop; committee reviews not performed",
                                      extra={"label": self.label,
                                             "intents": [i["id"] for i in doc.get("intents", [])]}), date=date)

    def log_would_have_armed(self, phase, date):
        doc = vpre.load(self.preclear_path)
        if not doc:
            return
        changed = False
        for it in doc.get("intents", []):
            if it["status"] != vpre.TRIGGERED or it.get("handed") or it.get("shadow_logged"):
                continue
            if not str(it.get("reason") or "").startswith("review missing"):
                continue
            shadow.shadow_append({"proposal_id": f"preclear:{it['id']}", "symbol": f"US.{it['symbol']}",
                                  "side": it["side"], "qty": it.get("entry_qty") or it.get("preclear_qty"),
                                  "entry_price": it.get("entry_price"), "stop": it.get("entry_stop"),
                                  "sleeve": it.get("sleeve"), "unfiltered": True, "is_entry": True,
                                  "verdict": "NOT_REVIEWED", "may_send": False,
                                  "now_ts": time.time() if not self.dry else tick_dt(self.et_date, it["triggered_et"]).timestamp(),
                                  "label": self.label, "shadow_review": "NOT_REVIEWED(shadow)",
                                  "synthetic_data": bool(doc.get("synthetic_data"))}, date=date)
            ledger.append(ledger.decision(phase, "WOULD_HAVE_ARMED", symbol=f"US.{it['symbol']}", side=it["side"],
                                          qty=it.get("entry_qty"),
                                          reason="NOT_REVIEWED(shadow): trigger fired but no committee review exists; "
                                                 "would have entered if reviewed. No order.",
                                          extra={"label": self.label, "preclear_id": it["id"],
                                                 "entry_price": it.get("entry_price"), "stop": it.get("entry_stop")}),
                          date=date)
            it["shadow_logged"] = True
            changed = True
        if changed:
            vpre.save(self.preclear_path, doc)

    # -- practice order bridge ----------------------------------------------
    def bridge_wait(self, date):
        book = execution.Ledger(self.orders_path)
        calls = [c for c in book.outbox(100) if c["key"] not in self.bridge_requested]
        if not calls:
            return
        for c in calls:
            self.bridge_requested.add(c["key"])
            ledger.append(ledger.decision("session", "BRIDGE_REQUEST", reason="waiting up to 60 s for the order bridge",
                                          extra={"label": self.label, "key": c["key"], "arguments": c["arguments"]}),
                          date=date)
        (self.state_dir / "bridge_outbox.json").write_text(json.dumps(
            {"requested_ts": time.time(), "calls": calls}, indent=1))
        deadline = time.time() + BRIDGE_TIMEOUT_S
        pending = {c["key"] for c in calls}
        while pending and time.time() < deadline and not self.stop_requested():
            time.sleep(2)
            book = execution.Ledger(self.orders_path)
            pending = {k for k in pending if book.intents.get(k, {}).get("status") == execution.INTENT}
        book = execution.Ledger(self.orders_path)
        for key in list(pending):
            it = book.intents.get(key)
            if it is None or it["status"] != execution.INTENT:
                continue
            ledger.append(ledger.decision("session", "BRIDGE_TIMEOUT",
                                          reason="no bridge answer within 60 s; intent cancelled and degraded to "
                                                 "shadow (no retry)",
                                          extra={"label": self.label, "key": key}), date=date)
            shadow.shadow_append({"proposal_id": it.get("proposal_id") or key, "symbol": f"US.{it['code']}",
                                  "side": it["side"], "qty": it["qty"], "entry_price": it["price"],
                                  "stop": it.get("stop_price"), "sleeve": it.get("sleeve"),
                                  "unfiltered": True, "is_entry": it["purpose"] == "ENTRY",
                                  "verdict": "APPROVE", "may_send": False, "now_ts": time.time(),
                                  "label": self.label, "bridge_timeout": True, "synthetic_data": False}, date=date)
            book._event(it, execution.CANCELLED, reason="BRIDGE_TIMEOUT: degraded to shadow")
        book.save()

    # -- sentinel observe-only -----------------------------------------------
    def sentinel_observe(self, now, date):
        if time.time() - self.last_sentinel_ts < IDLE_CYCLE_S:
            return
        self.last_sentinel_ts = time.time()
        policy = yaml.safe_load(Path(self.policy_path).read_text())
        news = ROOT / "state" / "moomoo_news.json"
        spath = ledger.runs_dir(date) / "sentinel.jsonl"
        before = spath.stat().st_size if spath.exists() else 0
        try:
            sentinel.poll_once(policy, self.universe, news_file=str(news) if news.exists() else None,
                               observe_only=True)
        except Exception as e:
            ledger.append(ledger.decision("session", "SENTINEL_ERROR", reason=str(e)[:200],
                                          extra={"label": self.label}), date=date)
            return
        # would-be flags land next to the decisions they would have affected
        if spath.exists():
            with open(spath) as fh:
                fh.seek(before)
                new = [json.loads(l) for l in fh if l.strip()]
            would = [r for r in new if r.get("event") == "sentinel_headline" and r.get("actions")]
            if would:
                ledger.append(ledger.decision("session", "SENTINEL_WOULD_FLAG",
                                              reason="sentinel disabled; observe-only flags that would have blocked "
                                                     "entries / tightened stops",
                                              extra={"label": self.label,
                                                     "flags": [{"headline": r["headline"]["text"][:160],
                                                                "symbols": r["score"]["symbols"],
                                                                "actions": r["actions"]} for r in would]}), date=date)

    # -- main loops ----------------------------------------------------------
    def run_dry(self):
        start_hm = str(self.args.dry_clock)[11:16] if len(str(self.args.dry_clock)) > 10 else None
        self.heartbeat()
        for hm, phase, kw in self.ticks:
            if self.stop_requested():
                self.release("STOPPED")
                return {"status": "STOPPED"}
            if start_hm and _min(hm) < _min(start_hm):
                continue
            self.run_tick(phase, tick_dt(self.et_date, hm), kw)
            self.next_tick = None
            self.heartbeat()
            if phase == "postmortem":
                break
        summary = {"status": "DONE", "label": self.label, "et_date": self.et_date, "mode": self.mode,
                   "cycles": self.cycles, "errors": self.errors,
                   "note": "fast replay; window override labelled; reviews NOT_REVIEWED(shadow); nothing sent"}
        (self.root / "session_summary.json").write_text(json.dumps(summary, indent=1))
        self.release("EXITED")
        return summary

    def run_live(self):
        now = datetime.now(timezone.utc)
        skipped = 0
        while self.tick_idx < len(self.ticks):
            hm, phase, kw = self.ticks[self.tick_idx]
            if (now - tick_dt(self.et_date, hm)).total_seconds() > MISSED_TICK_GRACE_S:
                self.tick_idx += 1
                skipped += 1
            else:
                break
        ledger.append(ledger.decision("session", "SESSION_START",
                                      reason=f"{self.mode} runner started; {skipped} past ticks skipped",
                                      extra={"label": self.label, "pid": os.getpid(), "et_date": self.et_date,
                                             "practice_size": self.practice_size if self.mode == "practice" else None}))
        self.keep_awake()
        self.heartbeat()
        last_cycle = 0.0
        last_heartbeat = 0.0
        done = False
        while not done:
            if self.stop_requested():
                ledger.append(ledger.decision("session", "SESSION_STOP", reason="stop requested; clean exit",
                                              extra={"label": self.label}))
                self.release("STOPPED")
                return {"status": "STOPPED"}
            now = datetime.now(timezone.utc)
            while self.tick_idx < len(self.ticks):
                hm, phase, kw = self.ticks[self.tick_idx]
                tdt = tick_dt(self.et_date, hm)
                if tdt > now:
                    self.next_tick = {"phase": phase, "et": hm}
                    break
                self.tick_idx += 1
                if (now - tdt).total_seconds() > MISSED_TICK_GRACE_S:
                    ledger.append(ledger.decision("session", "MISSED_TICK",
                                                  reason=f"{phase} {hm} ET missed by >10 min (sleep?); logged, continuing",
                                                  extra={"label": self.label}))
                    continue
                self.run_tick(phase, now, kw)
                last_cycle = time.time()
                if phase == "postmortem":
                    done = True
                    break
            if done:
                break
            if time.time() - last_cycle >= IDLE_CYCLE_S:
                # idle cadence: outside scheduled ticks (e.g. market closed) every cycle still logs
                # NO_ACTION with the calendar reason
                self.run_tick("stops", now, {})
                last_cycle = time.time()
            if time.time() - last_heartbeat >= HEARTBEAT_S:
                self.heartbeat()
                last_heartbeat = time.time()
            if self.args.max_minutes and time.time() - self.started_ts >= self.args.max_minutes * 60:
                ledger.append(ledger.decision("session", "SESSION_STOP",
                                              reason=f"--max-minutes {self.args.max_minutes} reached (test run)",
                                              extra={"label": self.label}))
                self.release("EXITED")
                return {"status": "MAX_MINUTES_EXIT", "cycles": self.cycles, "errors": self.errors}
            nxt = tick_dt(self.et_date, self.ticks[self.tick_idx][0]) if self.tick_idx < len(self.ticks) else None
            wait = min(HEARTBEAT_S, max(1.0, (nxt - datetime.now(timezone.utc)).total_seconds())) if nxt else HEARTBEAT_S
            time.sleep(wait)
        ledger.append(ledger.decision("session", "SESSION_END", reason="postmortem complete; runner exits by itself",
                                      extra={"label": self.label, "cycles": self.cycles, "errors": self.errors}))
        self.release("EXITED")
        return {"status": "DONE", "cycles": self.cycles, "errors": self.errors}


def do_stop(out=None):
    root = Path(out) if out else ROOT
    state = root / "state"
    lock = state / "session.lock"
    if not lock.exists():
        return {"status": "NOT_RUNNING"}
    info = json.loads(lock.read_text())
    (state / "session.stop").write_text(json.dumps({"requested_ts": time.time(), "by": "run_session.py --stop"}))
    return {"status": "STOP_REQUESTED", "pid": info.get("pid"), "note": "runner exits cleanly within 30 s"}


def main(argv=None):
    ap = argparse.ArgumentParser(description="VETO local session runner (shadow / practice); no MCP, no LLM")
    ap.add_argument("--mode", choices=["shadow", "practice"], default="shadow")
    ap.add_argument("--practice-size", choices=["one-share", "competition"], default="one-share",
                    help="practice mode sizing: one-share (default, 1 share SPY/QQQ) or competition "
                         "(policy size on fixed $100k notional equity, conservative tier, 0.5x earn-step)")
    ap.add_argument("--dry-clock", help="ET date (YYYY-MM-DD) or datetime (YYYY-MM-DDTHH:MM) to replay fast")
    ap.add_argument("--out", help="isolated output root for --dry-clock (default runs/replay-session-<date>)")
    ap.add_argument("--stop", action="store_true", help="request a clean stop of the running session")
    ap.add_argument("--max-minutes", type=int, help="exit after N minutes (real-clock testing only)")
    args = ap.parse_args(argv)
    if args.stop:
        print(json.dumps(do_stop(args.out)))
        return 0
    if args.dry_clock and len(str(args.dry_clock)) > 10:
        datetime.fromisoformat(str(args.dry_clock))     # validate early
    runner = Runner(args)
    busy = runner.acquire_lock()
    if busy:
        print(json.dumps(busy))
        return 2

    def _sig(signum, frame):
        runner.stop_flag = True
    signal.signal(signal.SIGTERM, _sig)
    signal.signal(signal.SIGINT, _sig)
    try:
        result = runner.run_dry() if runner.dry else runner.run_live()
    except BaseException:
        runner.release("CRASHED")
        raise
    print(json.dumps(result, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())