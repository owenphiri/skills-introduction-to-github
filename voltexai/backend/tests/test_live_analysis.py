"""Live analysis layer: real-candle routing, data-source labelling, risk maths."""
import asyncio

import pytest

from backend.services import data_providers, live_analysis as L, market_service


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def _fresh_cache():
    L.clear_cache()
    yield
    L.clear_cache()


def test_normalize_symbol_aliases():
    assert L.normalize_symbol("eur/usd") == "EURUSD"
    assert L.normalize_symbol("Gold") == "XAUUSD"
    assert L.normalize_symbol("btc") == "BTCUSD"
    assert L.normalize_symbol("us500") == "SPX500"


def test_unknown_symbol_and_timeframe_are_errors_not_exceptions():
    assert "error" in run(L.technical_signal("NOTREAL", "H1"))
    assert "error" in run(L.technical_signal("EURUSD", "W1"))
    assert "error" in run(L.liquidity_read("EURUSD", "M15", "UP"))


def test_synthetic_results_are_labelled():
    sig = run(L.technical_signal("EURUSD", "H1"))
    assert sig["data_source"] == "synthetic"
    assert "simulated" in sig["data_note"].lower()
    td = run(L.top_down("XAUUSD", "intraday"))
    assert td["verdict"] in ("TRADE", "WAIT") and td["data_source"] == "synthetic"


def _real_candles(base: float, n: int = 200) -> list[dict]:
    """A clean uptrend far from the synthetic seed, so we can tell sources apart."""
    out, t0 = [], 1_700_000_000
    for i in range(n):
        o = base + i * 0.5
        out.append({"time": t0 + i * 3600, "open": o, "high": o + 0.8,
                    "low": o - 0.3, "close": o + 0.5, "volume": 100})
    return out


def test_real_candles_drive_the_engines(monkeypatch):
    from backend.config import settings
    monkeypatch.setattr(settings, "MARKET_DATA_PROVIDER", "auto")
    fake = _real_candles(5000.0)

    async def td(symbol, timeframe, count):
        return fake[-count:]

    monkeypatch.setattr(data_providers, "twelvedata_candles", td)
    sig = run(L.technical_signal("XAUUSD", "H1"))
    assert sig["data_source"] == "twelvedata"
    # levels come from the real series (~5000-5100), not the synthetic seed (~2335)
    assert sig["price"] > 4000
    hist = run(L.price_history("XAUUSD", "H1", 30))
    assert hist["data_source"] == "twelvedata" and hist["close"] > 4000
    assert len(hist["candles"]) == 30


def test_vendor_failure_falls_back_to_synthetic(monkeypatch):
    from backend.config import settings
    monkeypatch.setattr(settings, "MARKET_DATA_PROVIDER", "auto")

    async def boom(*_a, **_k):
        raise RuntimeError("vendor down")

    monkeypatch.setattr(data_providers, "twelvedata_candles", boom)
    monkeypatch.setattr(data_providers, "alphavantage_candles", boom)
    candles, src = run(L.fetch_candles("EURUSD", "H1", 120))
    assert src == "synthetic" and len(candles) == 120


def test_candles_are_cached(monkeypatch):
    from backend.config import settings
    monkeypatch.setattr(settings, "MARKET_DATA_PROVIDER", "auto")
    calls = {"n": 0}

    async def td(symbol, timeframe, count):
        calls["n"] += 1
        return _real_candles(1.1, count)

    monkeypatch.setattr(data_providers, "twelvedata_candles", td)
    run(L.fetch_candles("EURUSD", "H4", 200))
    run(L.fetch_candles("EURUSD", "H4", 200))
    assert calls["n"] == 1


def test_position_size_usd_quoted():
    out = run(L.position_size("XAUUSD", 2335.0, 2325.0, 100.0))
    assert out["units"] == 10.0 and out["risk_amount_usd"] == 100.0


def test_position_size_converts_quote_currency(monkeypatch):
    async def price(sym):
        return {"USDJPY": 150.0}.get(sym)

    monkeypatch.setattr(market_service, "get_price", price)
    out = run(L.position_size("USDJPY", 150.0, 149.5, 100.0))
    # 0.5 JPY per unit = 0.5/150 USD -> 100 USD buys 30,000 units
    assert out["units"] == 30000.0
    assert abs(out["risk_amount_usd"] - 100.0) < 0.01


def test_position_size_rejects_bad_input():
    assert "error" in run(L.position_size("EURUSD", 1.1, 1.1, 100))
    assert "error" in run(L.position_size("EURUSD", 1.1, 1.09, -5))


def test_scan_is_capped_and_reports_unknowns():
    out = run(L.scan_setups("H1", ["EURUSD", "NOPE"] + ["GBPUSD"] * 20, "C"))
    assert out["scanned"].count("GBPUSD") <= L.SCAN_LIMIT
    assert out["unknown"] == ["NOPE"]
    for s in out["setups"]:
        assert s["direction"] in ("LONG", "SHORT")


def test_mcp_analysis_tools_match_the_copilot_layer():
    from mcp_server import analysis_tools
    a = run(analysis_tools.top_down_analysis("EURUSD", "day"))
    b = run(L.top_down("EURUSD", "day"))
    assert a["verdict"] == b["verdict"] and a["data_source"] == b["data_source"]
    assert "error" in run(analysis_tools.top_down_analysis("EURUSD", "weekly"))
    assert "events" in analysis_tools.economic_calendar(1)
