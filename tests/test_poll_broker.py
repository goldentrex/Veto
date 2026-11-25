import hashlib
import json

import poll_broker as pb

PIN = "5830147"


def use(eid, name, acc=PIN, ts="2026-11-19T00:20:50Z"):
    return {"type": "agent.mcp_tool_use", "id": eid, "name": name,
            "input": {"acc_id": acc}, "processed_at": ts}


def res(eid, use_id, payload, ts="2026-11-19T00:20:55Z", is_error=False):
    return {"type": "agent.mcp_tool_result", "id": eid, "mcp_tool_use_id": use_id,
            "is_error": is_error, "processed_at": ts,
            "content": [{"type": "text", "text": json.dumps(payload)}]}


def ok_funds(equity="100000"):
    return {"ret_code": 0, "data": {"balance": equity, "mv": "0", "total_asset": equity,
                                    "unrealized_profit": None}}


def ok_list(key):
    return {"ret_code": 0, "data": {key: []}, "pagination": {"has_more": False}}


def triple_evs(ts="2026-11-19T00:20:50Z"):
    return [
        use("u1", "sim_trade_cash_info", ts=ts), res("r1", "u1", ok_funds()),
        use("u2", "sim_trade_position_list", ts=ts), res("r2", "u2", ok_list("positions")),
        use("u3", "sim_trade_history_order_list", ts=ts), res("r3", "u3", ok_list("orders")),
    ]


def test_extract_triple_complete():
    got = pb.extract_triple(triple_evs(), PIN)
    assert got is not None
    triple, ts = got
    assert set(triple) == set(pb.TOOLS)
    assert ts == pb.epoch("2026-11-19T00:20:50Z")


def test_extract_picks_latest_per_tool():
    evs = triple_evs() + [
        use("u4", "sim_trade_cash_info", ts="2026-11-19T00:25:50Z"),
        res("r4", "u4", ok_funds("100500"), ts="2026-11-19T00:25:55Z"),
    ]
    triple, ts = pb.extract_triple(evs, PIN)
    assert triple["sim_trade_cash_info"]["data"]["total_asset"] == "100500"
    assert ts == pb.epoch("2026-11-19T00:20:50Z")  # min across the triple


def test_extract_ignores_other_account_errors_and_incomplete():
    evs = triple_evs()
    evs[1] = res("r1", "u1", ok_funds(), is_error=True)
    assert pb.extract_triple(evs, PIN) is None
    evs = triple_evs()
    evs[0] = use("u1", "sim_trade_cash_info", acc="9999999")
    assert pb.extract_triple(evs, PIN) is None
    assert pb.extract_triple(triple_evs()[:4], PIN) is None


def test_validate_rejects_bad_payloads():
    triple, _ = pb.extract_triple(triple_evs(), PIN)
    assert pb.validate(triple, PIN) is None
    bad = json.loads(json.dumps(triple))
    bad["sim_trade_cash_info"]["ret_code"] = 1
    assert pb.validate(bad, PIN) == "sim_trade_cash_info: ret_code"
    bad = json.loads(json.dumps(triple))
    bad["sim_trade_cash_info"]["data"]["acc_id"] = "9999999"
    assert pb.validate(bad, PIN) == "sim_trade_cash_info: account"
    bad = json.loads(json.dumps(triple))
    bad["sim_trade_history_order_list"]["pagination"] = {"has_more": True}
    assert pb.validate(bad, PIN) == "sim_trade_history_order_list: incomplete history"
    bad = json.loads(json.dumps(triple))
    bad["sim_trade_cash_info"]["data"]["total_asset"] = "0"
    assert pb.validate(bad, PIN) == "funds: equity"
    bad = json.loads(json.dumps(triple))
    del bad["sim_trade_position_list"]["data"]["positions"]
    assert pb.validate(bad, PIN) == "sim_trade_position_list: positions list"
    bad = json.loads(json.dumps(triple))
    bad["sim_trade_history_order_list"]["data"]["orders"] = [{
        "order_id": "1", "symbol": "TEAM", "side": 1, "qty": "inf", "cum_qty": "0",
        "price": "140", "avg_fill_price": "0", "status": 2, "order_type": 1,
        "create_time": "1", "update_time": "1",
    }]
    assert pb.validate(bad, PIN).startswith("sim_trade_history_order_list: broker order 0.qty malformed")


def test_install_seals_hashes_and_skips_older(tmp_path):
    triple, ts = pb.extract_triple(triple_evs(), PIN)
    assert pb.install(tmp_path, PIN, ts, triple) is True
    meta = json.loads((tmp_path / "snapshot.json").read_text())
    assert meta["account_id"] == PIN and meta["observed_at"] == ts
    for name in ("funds", "positions", "orders"):
        blob = (tmp_path / f"{name}.json").read_bytes()
        assert hashlib.sha256(blob).hexdigest() == meta["sha256"][name]
    assert pb.install(tmp_path, PIN, ts - 10, triple) is False
    assert pb.install(tmp_path, PIN, ts + 10, triple) is True
    assert json.loads((tmp_path / "snapshot.json").read_text())["observed_at"] == ts + 10