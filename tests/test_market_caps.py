"""R2 reference data: market_caps must source ETF fund assets when marketCap is absent.
2026-11-18: XLP (a valid sleeve-E top-3 holding) was gate-HOLDed because no real size figure
existed for it; the fallback keeps fail-closed behaviour when nothing real is available."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from veto import data  # noqa: E402


class _FakeTicker:
    def __init__(self, cap, assets):
        self.fast_info = {"marketCap": cap}
        self.info = {"totalAssets": assets}


def _setup(tmp_path, monkeypatch, tickers):
    import yfinance
    monkeypatch.setattr(data, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(data, "ROOT", tmp_path)
    monkeypatch.setattr(yfinance, "Ticker", lambda sym: tickers[sym])


def test_etf_falls_back_to_real_total_assets(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, {"XLP": _FakeTicker(None, 15_027_510_272)})
    assert data.market_caps(["XLP"]) == {"XLP": 15_027_510_272.0}
    cached = json.loads((tmp_path / "cache" / "market_caps.json").read_text())
    assert cached["XLP"] == 15_027_510_272.0


def test_stock_market_cap_still_preferred(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, {"AAPL": _FakeTicker(3e12, 999)})
    assert data.market_caps(["AAPL"]) == {"AAPL": 3e12}


def test_missing_everywhere_falls_back_to_moomoo_file_then_none(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, {"XLP": _FakeTicker(None, None), "GLD": _FakeTicker(None, None)})
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "market_caps_moomoo.json").write_text(json.dumps({"XLP": 15e9}))
    assert data.market_caps(["XLP", "GLD"]) == {"XLP": 15e9, "GLD": None}


def test_fetch_failure_never_fabricates_a_cap(tmp_path, monkeypatch):
    import yfinance
    def boom(sym):
        raise RuntimeError("network down")
    monkeypatch.setattr(data, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(data, "ROOT", tmp_path)
    monkeypatch.setattr(yfinance, "Ticker", boom)
    assert data.market_caps(["XLP"]) == {"XLP": None}
