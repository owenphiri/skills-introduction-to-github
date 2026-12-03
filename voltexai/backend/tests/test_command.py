"""Command bar: Claude interpretation is schema-bound and re-validated."""
import json
from types import SimpleNamespace as NS

import pytest

from backend.config import settings
from backend.services import command_ai


class _FakeMessages:
    def __init__(self, payload, stop="end_turn"):
        self.payload, self.stop, self.calls = payload, stop, []

    async def create(self, **params):
        self.calls.append(params)
        return NS(stop_reason=self.stop, content=[NS(type="text", text=json.dumps(self.payload))])


def _install(monkeypatch, payload, stop="end_turn"):
    m = _FakeMessages(payload, stop)
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(command_ai, "_get_client", lambda: NS(messages=m, beta=NS(messages=m)))
    return m


def _action(**kw):
    base = {k: None for k in command_ai.ACTION_SCHEMA["properties"]}
    return {**base, "explanation": "ok", **kw}


def test_interpret_sends_a_strict_schema_and_low_effort(client, free_user, monkeypatch):
    fake = _install(monkeypatch, _action(intent="topdown", symbol="gold", mode="intraday"))
    r = client.post("/api/command/interpret", headers=free_user["headers"],
                    json={"text": "what's the top down on gold for intraday"})
    assert r.status_code == 200
    a = r.json()["action"]
    assert a["intent"] == "topdown" and a["symbol"] == "XAUUSD" and a["mode"] == "intraday"
    p = fake.calls[0]
    assert p["output_config"]["effort"] == "low"
    assert p["output_config"]["format"]["schema"]["additionalProperties"] is False
    assert p["fallbacks"] == "default"


@pytest.mark.parametrize("raw,expect", [
    (_action(intent="navigate", route="/admin/secret"), {"intent": "unknown"}),
    (_action(intent="chart", symbol="NOTREAL"), {"intent": "ask_copilot"}),
    (_action(intent="deploy"), {"intent": "navigate", "route": "/eas"}),
    (_action(intent="backtest", ea_id="made-up"), {"intent": "navigate", "route": "/strategy-builder"}),
    (_action(intent="trade", symbol="eurusd", side="buy", risk_percent=40),
     {"intent": "trade", "symbol": "EURUSD", "risk_percent": None}),
    (_action(intent="chart", symbol="BTC", timeframe="W1"), {"symbol": "BTCUSD", "timeframe": None}),
])
def test_model_output_is_revalidated(raw, expect):
    out = command_ai._clean(raw, "original text")
    for k, v in expect.items():
        assert out[k] == v, (k, out)
    if out["intent"] == "ask_copilot":
        assert out["question"] == "original text"


def test_refusal_and_missing_key_are_clean_errors(client, free_user, monkeypatch):
    _install(monkeypatch, _action(intent="unknown"), stop="refusal")
    r = client.post("/api/command/interpret", headers=free_user["headers"], json={"text": "x"})
    assert r.status_code == 503 and "declined" in r.json()["detail"]
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
    r = client.post("/api/command/interpret", headers=free_user["headers"], json={"text": "x"})
    assert r.status_code == 503 and "not configured" in r.json()["detail"]


def test_interpret_requires_login(client):
    assert client.post("/api/command/interpret", json={"text": "hi"}).status_code in (401, 403)
