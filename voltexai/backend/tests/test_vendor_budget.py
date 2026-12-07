"""Twelve Data credit budget, limit back-off, real-price reuse and parallel quotes."""
import asyncio
import time

from backend.config import settings
from backend.services import data_providers, market_service
from backend.services.data_providers import _CreditBudget


def test_budget_per_minute_and_reserve():
    b = _CreditBudget(per_min=3, per_day=10)
    assert [b.take() for _ in range(4)] == [True, True, True, False]
    b2 = _CreditBudget(per_min=100, per_day=10)
    assert sum(b2.take(reserve=4) for _ in range(10)) == 6       # 4 kept back for candles
    assert b2.take() is True                                       # candles may still spend


def test_refusal_backs_off():
    b = _CreditBudget(per_min=100, per_day=1000)
    b.refused("You have run out of API credits for the current minute")
    assert b.take() is False and 0 < b.status()["cooling_down_s"] <= 60
    b.refused("daily limit reached for the day")
    assert b.status()["cooling_down_s"] > 60


def test_limit_reply_triggers_backoff(monkeypatch):
    b = _CreditBudget(per_min=100, per_day=1000)
    monkeypatch.setattr(data_providers, "TD_BUDGET", b)
    assert data_providers._td_limited({"status": "error", "code": 429,
                                       "message": "You have run out of API credits"})
    assert b.take() is False
    assert not data_providers._td_limited({"status": "ok"})


def test_real_quote_reused_and_kept_when_vendor_is_busy(monkeypatch):
    monkeypatch.setattr(settings, "MARKET_DATA_PROVIDER", "auto")
    monkeypatch.setattr(settings, "VENDOR_QUOTE_REFRESH_S", 60)
    calls = []

    async def vendor(symbol):
        calls.append(symbol)
        return None if len(calls) > 1 else {"price": 4100.5, "prev_close": 4090.0,
                                            "high": 4110.0, "low": 4080.0, "source": "twelvedata"}

    async def none(*a, **k):
        return None
    monkeypatch.setattr(data_providers, "twelvedata_quote", vendor)
    monkeypatch.setattr(data_providers, "alphavantage_quote", none)
    market_service._last_real.clear(); market_service._quote_cache.clear()
    inst = market_service.get_instrument("XAUUSD")
    q1 = asyncio.run(market_service._fetch_quote("XAUUSD", inst))
    q2 = asyncio.run(market_service._fetch_quote("XAUUSD", inst))       # within refresh window
    assert q1.price == q2.price == 4100.5 and calls == ["XAUUSD"]
    # past the refresh window the vendor is busy: keep the real price, not a simulated one
    market_service._last_real["XAUUSD"] = (q1, time.time() - 120)
    q3 = asyncio.run(market_service._fetch_quote("XAUUSD", inst))
    assert q3.price == 4100.5 and calls == ["XAUUSD", "XAUUSD"]
    market_service._last_real.clear(); market_service._quote_cache.clear()


def test_get_quotes_runs_in_parallel(monkeypatch):
    async def slow(symbol):
        await asyncio.sleep(0.2)
        return market_service._make_quote(symbol, market_service.get_instrument(symbol),
                                          1.0, 1.0, 1.0, 1.0, "synthetic")
    monkeypatch.setattr(market_service, "get_quote", slow)
    syms = ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD", "US30", "NAS100", "BTCUSD", "ETHUSD"]
    t = time.time()
    out = asyncio.run(market_service.get_quotes(syms))
    assert [q["symbol"] for q in out] == syms and time.time() - t < 0.8
