#!/usr/bin/env python3.11
"""Minute news poller; emits defensive flags only, never orders."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import yaml

import fastjudge
from veto import ledger

ROOT = Path(__file__).resolve().parent.parent
FEEDS = {
    "fed": "https://www.federalreserve.gov/feeds/press_all.xml",
    "white_house": "https://www.whitehouse.gov/news/feed/",
    "treasury": "https://home.treasury.gov/rss.xml",
    "sec": "https://www.sec.gov/news/pressreleases.rss",
}


def _timestamp(value):
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value) / 1000 if value > 100_000_000_000 else float(value)
    try:
        return parsedate_to_datetime(str(value)).timestamp()
    except (ValueError, TypeError):
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            return dt.timestamp() if dt.tzinfo else dt.replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            return None


def saved_news(path):
    obj = json.loads(Path(path).read_text())
    if isinstance(obj, dict) and "content" in obj:
        texts = [x.get("text", "") for x in obj["content"] if x.get("type") == "text"]
        obj = json.loads("".join(texts))
    while isinstance(obj, dict):
        for key in ("data", "news", "items", "list", "results", "news_list"):
            if key in obj:
                obj = obj[key]
                break
        else:
            raise ValueError("unrecognized Moomoo news envelope")
    if not isinstance(obj, list):
        raise ValueError("Moomoo news items must be a list")
    out = []
    for x in obj:
        if not isinstance(x, dict):
            continue
        text = x.get("title") or x.get("headline")
        if not text:
            continue
        out.append({"source": "moomoo", "text": str(text)[:1600],
                    "published_ts": _timestamp(x.get("publish_time") or x.get("published_at") or x.get("time")),
                    "symbols": x.get("symbols") or [], "url": x.get("url")})
    return out


def rss_news(source, url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "VETO research news sentinel/1.2",
                                               "Accept": "application/rss+xml, application/atom+xml"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000 or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("oversized or entity-bearing RSS")
    root = ET.fromstring(raw)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    items = root.findall(".//item") or root.findall("atom:entry", ns)
    if root.tag not in ("rss", "{http://www.w3.org/2005/Atom}feed"):
        raise ValueError("endpoint did not return RSS or Atom")
    out = []
    for item in items:
        text = item.findtext("title") or item.findtext("atom:title", namespaces=ns)
        if not text:
            continue
        published = item.findtext("pubDate") or item.findtext("atom:published", namespaces=ns) or item.findtext("atom:updated", namespaces=ns)
        link = item.findtext("link")
        if not link:
            element = item.find("atom:link", ns)
            link = element.get("href") if element is not None else None
        out.append({"source": source, "text": str(text)[:1600], "published_ts": _timestamp(published), "url": link})
    return out


def _read(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def poll_once(policy, universe, *, news_file=None, observe_only=True, now=None, fetch=rss_news):
    now = time.time() if now is None else now
    cfg = policy.get("sentinel", {})
    if not observe_only and not cfg.get("enabled", False):
        return {"status": "DISABLED", "new": 0, "flags_written": 0}
    mode = "observe" if observe_only else "active"
    state_path = ledger.ROOT / "state" / f"sentinel_{mode}.json"
    state = _read(state_path, {"seen": {}, "polls": 0})
    seen = {k: v for k, v in state["seen"].items() if now - v < 7 * 86400}
    records, errors, sources = [], [], {}
    feeds = cfg.get("feeds", FEEDS)
    for source, url in feeds.items():
        try:
            rows = fetch(source, url, cfg.get("timeout_seconds", 10))
            records.extend(rows)
            sources[source] = {"status": "OK", "items": len(rows)}
        except (OSError, ValueError, ET.ParseError) as e:
            error = {"event": "sentinel_source_error", "source": source, "error": str(e), "observed_ts": now}
            errors.append(error)
            sources[source] = {"status": "ERROR", "error": str(e)}
            ledger.append(error, path=ledger.runs_dir() / "sentinel.jsonl")
    if news_file:
        try:
            rows = saved_news(news_file)
            records.extend(rows)
            mtime = Path(news_file).stat().st_mtime
            published = [r["published_ts"] for r in rows if r.get("published_ts")]
            newest = max([mtime] + published)
            age_min = (now - newest) / 60.0
            stale = age_min > cfg.get("max_age_minutes", 60)
            sources["moomoo"] = {"status": "SAVED_FILE", "items": len(rows), "stale": stale,
                                 "age_minutes": round(age_min, 1), "file_mtime": mtime}
            if stale:
                ledger.append({"event": "sentinel_moomoo_stale", "observed_ts": now,
                               "age_minutes": round(age_min, 1), "path": str(news_file)},
                              path=ledger.runs_dir() / "sentinel.jsonl")
        except (OSError, ValueError, TypeError, KeyError) as e:
            errors.append({"source": "moomoo", "error": str(e)})
            sources["moomoo"] = {"status": "ERROR", "error": str(e)}
            ledger.append({"event": "sentinel_source_error", **errors[-1], "observed_ts": now},
                          path=ledger.runs_dir() / "sentinel.jsonl")
    else:
        sources["moomoo"] = {"status": "UNAVAILABLE", "reason": "no saved news file supplied"}
    flags_path = ledger.ROOT / "state" / "sentinel_flags.json"
    flags = _read(flags_path, {"mode": "active", "events": []}) if not observe_only else {"mode": "observe", "events": []}
    flags["events"] = [e for e in flags["events"] if e["until_ts"] > now]
    new, duplicates, proposed, fresh = 0, 0, 0, 0
    for head in records:
        identity = hashlib.sha256(" ".join(head["text"].casefold().split()).encode()).hexdigest()
        if identity in seen:
            duplicates += 1
            continue
        seen[identity] = now
        new += 1
        score = fastjudge.headline_judgment(head, universe, policy)
        published = head.get("published_ts")
        timely = published is not None and -300 <= now - published <= cfg.get("max_age_minutes", 60) * 60
        fresh += int(timely)
        actions = []
        if timely and score["impact"] >= cfg.get("flag_impact_min", 2):
            event = {"id": identity, "symbols": score["symbols"], "sectors": score["sectors"],
                     "until_ts": now + cfg.get("block_minutes", 15) * 60,
                     "tighten_fraction": cfg.get("tighten_fraction", 0.25), "early_cycle": True}
            actions = ["block_entries", "tighten_stops", "request_early_cycle"]
            flags["events"].append(event)
            proposed += 1
        ledger.append({"event": "sentinel_headline", "mode": mode, "observed_ts": now, "headline": head,
                       "score": score, "fresh": timely, "actions": actions, "applied": bool(actions) and not observe_only},
                      path=ledger.runs_dir() / "sentinel.jsonl")
    state.update({"seen": seen, "polls": state["polls"] + 1, "updated_ts": now, "sources": sources})
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=1) + "\n")
    if not observe_only:
        flags.update({"mode": "active", "updated_ts": now})
        flags_path.write_text(json.dumps(flags, indent=1) + "\n")
    result = {"status": "OBSERVE_ONLY" if observe_only else "FLAGS_ONLY", "poll": state["polls"],
              "new": new, "duplicates": duplicates, "fresh": fresh, "proposed_flags": proposed,
              "flags_written": 0 if observe_only else proposed, "errors": len(errors), "sources": sources}
    ledger.append({"event": "sentinel_poll", "observed_ts": now, **result}, path=ledger.runs_dir() / "sentinel.jsonl")
    return result


def active_flags(policy, now):
    if not policy.get("sentinel", {}).get("enabled", False):
        return []
    doc = _read(ledger.ROOT / "state" / "sentinel_flags.json", {})
    if doc.get("mode") != "active":
        return []
    return [e for e in doc.get("events", []) if e["until_ts"] > now]


def affects(flag, symbol, metadata):
    code = str(symbol).removeprefix("US.")
    return (not flag["symbols"] and not flag["sectors"]) or code in flag["symbols"] or metadata.get(code, {}).get("sector") in flag["sectors"]


def tighten_stops(book, flags, metadata, quotes, account_id):
    changed = []
    for it in book.open_entries(account_id):
        px, old = (quotes.get(it["code"]) or {}).get("price"), it.get("stop_price")
        if old is None or not isinstance(px, (int, float)) or isinstance(px, bool) or not math.isfinite(px) or px <= 0:
            continue
        long_ = it["side"] == "BUY"
        if (long_ and px <= old) or (not long_ and px >= old):
            continue
        applied = it.setdefault("meta", {}).setdefault("sentinel_applied", [])
        for flag in flags:
            if flag["id"] in applied or not affects(flag, it["code"], metadata):
                continue
            fraction = min(1.0, max(0.0, float(flag["tighten_fraction"])))
            target = round(old + (px - old) * fraction, 2)
            target = max(old, target) if long_ else min(old, target)
            if target != old:
                changed.append({"key": it["key"], "old_stop": old, "new_stop": target, "flag_id": flag["id"]})
                it["stop_price"] = target
                old = target
            applied.append(flag["id"])
    if flags:
        book.save()
    for change in changed:
        ledger.append({"event": "sentinel_stop_tightened", **change}, path=ledger.runs_dir() / "sentinel.jsonl")
    return changed


def main(argv=None):
    ap = argparse.ArgumentParser(description="Defensive news flags; disabled by default")
    ap.add_argument("--policy", default=str(ROOT / "config" / "policy.yaml"))
    ap.add_argument("--news", help="raw saved news_search JSON; reread each minute, never scraped or executed")
    ap.add_argument("--observe-only", action="store_true")
    ap.add_argument("--jev", action="store_true", help="load TYPESAFE_API_KEY from .env.local for Jev judgments")
    ap.add_argument("--duration", type=int, default=3600)
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args(argv)
    if args.jev and not fastjudge.load_local_key():
        print(json.dumps({"status": "HOLD", "reason": "TYPESAFE_API_KEY missing"}))
        return 1
    policy = yaml.safe_load(Path(args.policy).read_text())
    universe = yaml.safe_load((ROOT / "config" / "universe.yaml").read_text())
    if not args.observe_only and not policy.get("sentinel", {}).get("enabled", False):
        print(json.dumps({"status": "DISABLED"}))
        return 0
    started, start_ts = time.monotonic(), time.time()
    polls, new, fresh, errors, proposed = 0, 0, 0, 0, 0
    while True:
        result = poll_once(policy, universe, news_file=args.news, observe_only=args.observe_only)
        print(json.dumps(result), flush=True)
        polls += 1
        new += result["new"]
        fresh += result["fresh"]
        errors += result["errors"]
        proposed += result["proposed_flags"]
        elapsed = time.monotonic() - started
        if args.once or elapsed >= args.duration:
            break
        time.sleep(min(max(0, polls * policy.get("sentinel", {}).get("poll_seconds", 60) - elapsed), max(0, args.duration - elapsed)))
        if time.monotonic() - started >= args.duration:
            break
    summary = {"started_ts": start_ts, "ended_ts": time.time(), "duration_s": round(time.monotonic() - started, 2),
               "observe_only": args.observe_only, "polls": polls, "new_headlines": new, "fresh_headlines": fresh,
               "source_errors": errors, "proposed_flags": proposed, "flags_written": 0 if args.observe_only else proposed}
    path = ledger.runs_dir() / "sentinel_observation.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
