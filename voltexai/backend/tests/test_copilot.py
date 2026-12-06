"""AI Copilot: tool validation, proposals, confirm/reject gates and the agent loop."""
import asyncio
import json
from datetime import datetime, timedelta
from types import SimpleNamespace as NS

import pytest

from backend.config import settings
from backend.database import SessionLocal
from backend.models import TradeProposal, User
from backend.services import copilot_agent, copilot_tools, live_analysis, market_service


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def db():
    s = SessionLocal()
    yield s
    s.close()


def _ctx(db, user_id, events=None):
    user = db.get(User, user_id)
    ctx = copilot_tools.ToolContext(db=db, user=user)
    if events is not None:
        ctx.emit = events.append
    return ctx


def _good_trade(price: float, side: str = "buy") -> dict:
    d = price * 0.002
    sl, tp = (price - d, price + 2.5 * d) if side == "buy" else (price + d, price - 2.5 * d)
    return {"symbol": "EURUSD", "side": side, "order_type": "market", "entry": price,
            "stop_loss": round(sl, 5), "take_profit": round(tp, 5), "risk_percent": 1.0,
            "timeframe": "H1", "grade": "A",
            "rationale": "Top-down aligned long; test proposal."}


# ----------------------------- validation -----------------------------

def test_every_tool_schema_is_strict_and_streams_eagerly():
    for t in copilot_tools.api_tools():
        assert t["eager_input_streaming"] is True
        assert t["input_schema"]["additionalProperties"] is False
    assert "propose_trade" in copilot_tools.TOOL_NAMES
    # there is deliberately no tool that places an order directly
    assert not any(n in copilot_tools.TOOL_NAMES for n in ("place_order", "execute_trade"))


def test_validate_catches_types_enums_ranges_and_extras():
    schema = copilot_tools._SCHEMAS["propose_trade"]
    ok = _good_trade(1.08)
    assert copilot_tools.validate(schema, ok) == []
    bad = {**ok, "side": "long", "risk_percent": 9, "entry": "1.08", "extra": 1}
    errs = " ".join(copilot_tools.validate(schema, bad))
    for frag in ("side", "risk_percent", "entry", "extra"):
        assert frag in errs
    missing = {k: v for k, v in ok.items() if k != "stop_loss"}
    assert any("stop_loss" in e for e in copilot_tools.validate(schema, missing))


def test_run_tool_reports_invalid_input_without_running(client, paid_user, db):
    res, err = run(copilot_tools.run_tool("technical_signal", {"symbol": 5}, _ctx(db, paid_user["user_id"])))
    assert err and "INVALID_INPUT" in res
    res, err = run(copilot_tools.run_tool("no_such_tool", {}, _ctx(db, paid_user["user_id"])))
    assert err


def test_show_on_chart_emits_a_chart_event(client, paid_user, db):
    events = []
    res, err = run(copilot_tools.run_tool(
        "show_on_chart", {"symbol": "gold", "timeframe": "H4",
                          "levels": [{"price": 2330.5, "label": "Entry", "kind": "entry"}]},
        _ctx(db, paid_user["user_id"], events)))
    assert not err and res["symbol"] == "XAUUSD"
    assert events == [{"type": "chart", "symbol": "XAUUSD", "timeframe": "H4",
                       "levels": [{"price": 2330.5, "label": "Entry", "kind": "entry"}]}]


# ----------------------------- proposals -----------------------------

def test_wrong_side_stop_is_blocked_and_not_saved(client, paid_user, db):
    price = run(market_service.get_price("EURUSD"))
    t = _good_trade(price)
    t["stop_loss"] = round(price * 1.002, 5)            # stop above entry on a buy
    before = db.query(TradeProposal).count()
    res, _ = run(copilot_tools.run_tool("propose_trade", t, _ctx(db, paid_user["user_id"])))
    assert res["rejected"] and any("Stop loss" in r for r in res["reasons"])
    assert db.query(TradeProposal).count() == before


def test_risk_above_cap_is_blocked(client, paid_user, db, monkeypatch):
    monkeypatch.setattr(settings, "COPILOT_MAX_RISK_PCT", 0.5)
    price = run(market_service.get_price("EURUSD"))
    res, _ = run(copilot_tools.run_tool("propose_trade", _good_trade(price),
                                        _ctx(db, paid_user["user_id"])))
    assert res["rejected"] and any("cap" in r for r in res["reasons"])


def test_proposal_is_sized_saved_pending_and_emitted(client, paid_user, db):
    events = []
    price = run(market_service.get_price("EURUSD"))
    res, err = run(copilot_tools.run_tool("propose_trade", _good_trade(price),
                                          _ctx(db, paid_user["user_id"], events)))
    assert not err, res
    p = db.get(TradeProposal, res["proposal_id"])
    assert p.status == "pending" and p.qty > 0 and p.user_id == paid_user["user_id"]
    assert p.data_source == "synthetic"
    # paper account is unleveraged: the order must fit in cash
    assert p.qty * price <= 100_000
    assert events and events[0]["type"] == "proposal"
    assert events[0]["proposal"]["id"] == p.id
    checks = {c["check"] for c in json.loads(p.checklist)}
    assert "Levels computed from real market data" in checks


# ----------------------------- routes -----------------------------

def _make_proposal(db, user_id, **over):
    price = run(market_service.get_price("EURUSD"))
    res, err = run(copilot_tools.run_tool("propose_trade", {**_good_trade(price), **over},
                                          _ctx(db, user_id)))
    assert not err, res
    return res["proposal_id"]


def test_status_lists_tools_and_mode(client, paid_user):
    r = client.get("/api/copilot/status", headers=paid_user["headers"])
    assert r.status_code == 200
    body = r.json()
    assert body["account_mode"] == "paper" and "top_down_analysis" in body["tools"]
    assert body["max_risk_pct"] == settings.COPILOT_MAX_RISK_PCT


def test_confirm_executes_once_on_paper(client, paid_user, db):
    pid = _make_proposal(db, paid_user["user_id"])
    r = client.post(f"/api/copilot/proposals/{pid}/confirm", headers=paid_user["headers"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["proposal"]["status"] == "executed" and body["order"]
    # the paper broker now holds the stop and target and closes the position at them
    assert body["protection"] == "Stop loss and take profit were sent with the order."
    again = client.post(f"/api/copilot/proposals/{pid}/confirm", headers=paid_user["headers"])
    assert again.status_code == 409


def test_confirm_requires_a_paid_plan(client, free_user, db):
    pid = _make_proposal(db, free_user["user_id"])
    r = client.post(f"/api/copilot/proposals/{pid}/confirm", headers=free_user["headers"])
    assert r.status_code == 402


def test_cannot_confirm_someone_elses_proposal(client, paid_user, free_user, db):
    pid = _make_proposal(db, free_user["user_id"])
    r = client.post(f"/api/copilot/proposals/{pid}/confirm", headers=paid_user["headers"])
    assert r.status_code == 404


def test_expired_proposal_cannot_execute(client, paid_user, db):
    pid = _make_proposal(db, paid_user["user_id"])
    p = db.get(TradeProposal, pid)
    p.expires_at = datetime.utcnow() - timedelta(minutes=1)
    db.commit()
    r = client.post(f"/api/copilot/proposals/{pid}/confirm", headers=paid_user["headers"])
    assert r.status_code == 410
    db.refresh(p)
    assert p.status == "expired"


def test_execution_switch_and_reject(client, paid_user, db, monkeypatch):
    pid = _make_proposal(db, paid_user["user_id"])
    monkeypatch.setattr(settings, "COPILOT_EXECUTION_ENABLED", False)
    assert client.post(f"/api/copilot/proposals/{pid}/confirm",
                       headers=paid_user["headers"]).status_code == 403
    r = client.post(f"/api/copilot/proposals/{pid}/reject", headers=paid_user["headers"])
    assert r.status_code == 200 and r.json()["proposal"]["status"] == "rejected"
    listed = client.get("/api/copilot/proposals", headers=paid_user["headers"]).json()
    assert any(p["id"] == pid and p["status"] == "rejected" for p in listed["proposals"])


def test_stream_route_persists_the_exchange(client, paid_user, monkeypatch):
    async def fake_run(ctx, history, message):
        yield {"type": "delta", "text": "EURUSD: WAIT."}
        yield {"type": "done", "tokens_in": 10, "tokens_out": 5, "model": "m",
               "data_sources": ["synthetic"], "text": "EURUSD: WAIT."}

    monkeypatch.setattr(copilot_agent, "run", fake_run)
    r = client.post("/api/copilot/stream", json={"message": "Analyse EURUSD"},
                    headers=paid_user["headers"])
    assert r.status_code == 200
    assert '"type": "delta"' in r.text and '"type": "done"' in r.text
    cid = int(r.headers["X-Conversation-Id"])
    convo = client.get(f"/api/ai/conversations/{cid}", headers=paid_user["headers"]).json()
    assert [m["role"] for m in convo["messages"]] == ["user", "assistant"]


# ----------------------------- agent loop -----------------------------

class _FakeStream:
    def __init__(self, message, events):
        self.message, self.events = message, events

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def __aiter__(self):
        async def gen():
            for e in self.events:
                yield e
        return gen()

    async def get_final_message(self):
        return self.message


class _FakeClient:
    """Scripted stand-in for AsyncAnthropic: one queued response per request."""

    def __init__(self, script):
        self.script, self.calls = list(script), []
        self.beta = NS(messages=NS(stream=self._stream))
        self.messages = NS(stream=self._stream)

    def _stream(self, **params):
        # snapshot: the real SDK serialises the request at call time
        self.calls.append({**params, "messages": list(params["messages"])})
        content, stop = self.script.pop(0)
        events = [NS(type="text", text=b.text) for b in content if b.type == "text"]
        msg = NS(content=content, stop_reason=stop, model="claude-opus-5-5",
                 usage=NS(input_tokens=100, output_tokens=20))
        return _FakeStream(msg, events)


def _tool(id_, name, inp):
    return NS(type="tool_use", id=id_, name=name, input=inp)


def _text(t):
    return NS(type="text", text=t)


def _drive(monkeypatch, db, user_id, script, message="Should I trade EURUSD?"):
    fake = _FakeClient(script)
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(copilot_agent, "_get_client", lambda: fake)

    async def collect():
        return [e async for e in copilot_agent.run(_ctx(db, user_id), [], message)]

    return fake, run(collect())


def test_agent_runs_tools_and_feeds_results_back(client, paid_user, db, monkeypatch):
    live_analysis.clear_cache()
    fake, events = _drive(monkeypatch, db, paid_user["user_id"], [
        ([_text("Checking the top-down picture."),
          _tool("t1", "top_down_analysis", {"symbol": "EURUSD", "mode": "day"}),
          _tool("t2", "show_on_chart", {"symbol": "EURUSD", "timeframe": "H1", "levels": []})],
         "tool_use"),
        ([_text("Verdict: wait for H1 to align.")], "end_turn"),
    ])
    kinds = [e["type"] for e in events]
    assert kinds.count("tool_start") == 2 and "chart" in kinds and kinds[-1] == "done"
    results = [e for e in events if e["type"] == "tool_result"]
    assert all(r["ok"] for r in results)
    done = events[-1]
    assert done["data_sources"] == ["synthetic"] and "Verdict" in done["text"]
    assert done["tokens_in"] == 200

    first, second = fake.calls
    assert first["thinking"]["type"] == "adaptive"
    assert first["output_config"] == {"effort": settings.COPILOT_EFFORT}
    assert first["fallbacks"] == "default" and copilot_agent.FALLBACK_BETA in first["betas"]
    assert all(t["eager_input_streaming"] for t in first["tools"])
    returned = second["messages"][-1]["content"]
    assert [b["tool_use_id"] for b in returned] == ["t1", "t2"]
    assert json.loads(returned[0]["content"])["symbol"] == "EURUSD"


def test_agent_returns_invalid_input_as_tool_error(client, paid_user, db, monkeypatch):
    fake, events = _drive(monkeypatch, db, paid_user["user_id"], [
        ([_tool("t1", "technical_signal", {"symbol": "EURUSD", "timeframe": "W1"})], "tool_use"),
        ([_text("Retried.")], "end_turn"),
    ])
    sent = fake.calls[1]["messages"][-1]["content"][0]
    assert sent["is_error"] is True and "INVALID_INPUT" in sent["content"]


def test_agent_stops_on_refusal_and_truncation(client, paid_user, db, monkeypatch):
    _, events = _drive(monkeypatch, db, paid_user["user_id"], [([_text("")], "refusal")])
    assert any(e["type"] == "error" for e in events)
    assert not any(e["type"] == "tool_start" for e in events)

    _, events = _drive(monkeypatch, db, paid_user["user_id"], [
        ([_tool("t1", "propose_trade", {"symbol": "EURUSD"})], "max_tokens")])
    assert any(e["type"] == "error" for e in events)
    assert not any(e["type"] == "tool_start" for e in events)


def test_agent_without_key_explains_itself(client, paid_user, db, monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
    events = run(_collect(copilot_agent.run(_ctx(db, paid_user["user_id"]), [], "hi")))
    assert events == [{"type": "error", "message": events[0]["message"]}]
    assert "not configured" in events[0]["message"]


async def _collect(gen):
    return [e async for e in gen]
