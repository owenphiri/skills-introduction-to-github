"""Keyless live crypto candles from Binance's public market-data host."""
import asyncio

import pytest

from backend.config import settings
from backend.services import data_providers, live_analysis

KLINES = [[1_700_000_000_000 + i * 3_600_000, "100.0", "105.5", "99.0", str(101 + i), "12.5"]
          for i in range(80)]


class FakeResp:
    def __init__(self, data, status=200):
        self._data, self.status_code = data, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._data


class FakeClient:
    calls = []

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def get(self, url, params=None):
        FakeClient.calls.append((url, params))
        return FakeResp(KLINES)


@pytest.fixture
def fake_binance(monkeypatch):
    FakeClient.calls = []
    monkeypatch.setattr(data_providers.httpx, "AsyncClient", FakeClient)
    return FakeClient


def test_binance_candles_parse_and_use_public_host(fake_binance):
    rows = asyncio.run(data_providers.binance_candles("BTCUSD", "H1", 80))
    url, params = fake_binance.calls[0]
    assert url == "https://data-api.binance.vision/api/v3/klines"
    assert params == {"symbol": "BTCUSDT", "interval": "1h", "limit": 80}
    assert rows[0] == {"time": 1_700_000_000, "open": 100.0, "high": 105.5, "low": 99.0,
                       "close": 101.0, "volume": 12.5}


def test_binance_only_for_crypto(fake_binance):
    assert asyncio.run(data_providers.binance_candles("EURUSD", "H1", 50)) is None
    assert asyncio.run(data_providers.binance_candles("BTCUSD", "W1", 50)) is None
    assert fake_binance.calls == []


def test_live_analysis_uses_binance_without_keys(fake_binance, monkeypatch):
    monkeypatch.setattr(settings, "MARKET_DATA_PROVIDER", "auto")
    monkeypatch.setattr(settings, "TWELVEDATA_API_KEY", "")
    monkeypatch.setattr(settings, "ALPHAVANTAGE_API_KEY", "")
    live_analysis._CACHE.clear()
    candles, src = asyncio.run(live_analysis.fetch_candles("BTCUSD", "H1", 80))
    live_analysis._CACHE.clear()
    assert src == "binance" and len(candles) == 80
    # forex has no keyless feed: still simulated, and labelled so
    _, fx_src = asyncio.run(live_analysis.fetch_candles("EURUSD", "H1", 80))
    live_analysis._CACHE.clear()
    assert fx_src == "synthetic"


def test_binance_failure_falls_back(monkeypatch):
    class Down(FakeClient):
        async def get(self, url, params=None):
            return FakeResp({"code": 0, "msg": "restricted"}, status=451)
    monkeypatch.setattr(data_providers.httpx, "AsyncClient", Down)
    assert asyncio.run(data_providers.binance_candles("ETHUSD", "M15", 50)) is None


def test_per_symbol_signal_reports_its_data_source(client):
    sig = client.get("/api/signals/EURUSD?timeframe=H1").json()
    assert sig["data_source"] == "synthetic" and sig["symbol"] == "EURUSD"


def test_deep_analysis_endpoint(client):
    r = client.get("/api/signals/deep/XAUUSD?mode=day")
    assert r.status_code == 200
    d = r.json()
    assert d["symbol"] == "XAUUSD" and d["verdict"] and d["data_source"]
    assert {"range", "pools", "likely_draw"} <= set(d["liquidity"])
    assert all(lv["price"] and lv["kind"] in {"entry", "sl", "tp", "eq", "liquidity"} for lv in d["levels"])
    assert client.get("/api/signals/deep/NOPE").status_code == 404
