"""Strategy Builder API, plan gates, and the live EA fleet runner."""
import asyncio
import json

import pytest

from backend.config import settings
from backend.database import SessionLocal
from backend.models import EADeployment, EAFleetTrade, User
from backend.services import fleet_service, live_analysis, market_service, strategy_engine as E

SIMPLE = {"name": "Test long", "direction": "long",
          "entry": {"long": [[{"left": {"ind": "close"}, "op": ">", "right": {"value": 0}}]]},
          "exit": {"stop_atr": 1.0, "take_profit_r": 2.0}}


def run(coro):
    return asyncio.run(coro)


# ----------------------------- API -----------------------------

def test_catalog_and_preset_backtest_are_public(client):
    cat = client.get("/api/strategies/catalog").json()
    assert {p["ea_id"] for p in cat["presets"]} >= {"rl-alpha", "gold-hydra", "grid-guardian"}
    assert "crosses_above" in cat["ops"] and any(i["ind"] == "ema" for i in cat["indicators"])
    r = client.get("/api/strategies/presets/fx-sniper/backtest?bars=600")
    assert r.status_code == 200
    body = r.json()
    assert body["simulated_data"] is True and "Hypothetical" in body["disclaimer"]
    assert {"in_sample", "out_of_sample", "metrics"} <= set(body)
    assert client.get("/api/strategies/presets/nope/backtest").status_code == 404


def test_ea_catalogue_marks_every_ea_backtestable(client):
    eas = client.get("/api/eas").json()["eas"]
    assert all(e["backtestable"] and e["engine"] for e in eas)
    assert all(e["status"] == "Live" for e in eas)


def test_backtest_needs_login_and_validates(client, free_user):
    assert client.post("/api/strategies/backtest", json={"spec": SIMPLE}).status_code in (401, 403)
    ok = client.post("/api/strategies/backtest", headers=free_user["headers"],
                     json={"spec": SIMPLE, "bars": 600, "include_candles": True})
    assert ok.status_code == 200 and ok.json()["candles"]
    bad = client.post("/api/strategies/backtest", headers=free_user["headers"],
                      json={"spec": {**SIMPLE, "direction": "up"}})
    assert bad.status_code == 422 and "direction" in bad.json()["detail"]


def test_optimize_is_gated_to_trader(client, free_user, paid_user):
    body = {"spec": SIMPLE, "bars": 600,
            "knobs": [{"path": "exit.take_profit_r", "values": [1.5, 2.0]}]}
    assert client.post("/api/strategies/optimize", headers=free_user["headers"],
                       json=body).status_code == 402
    r = client.post("/api/strategies/optimize", headers=paid_user["headers"], json=body)
    assert r.status_code == 200 and r.json()["combinations_tested"] == 2


def test_saved_strategy_crud(client, free_user):
    H = free_user["headers"]
    s = client.post("/api/strategies", headers=H, json={"name": "Mine", "spec": SIMPLE,
                                                        "symbol": "GBPUSD", "timeframe": "H4"}).json()
    assert s["spec"]["name"] == "Mine"
    upd = client.put(f"/api/strategies/{s['id']}", headers=H,
                     json={"name": "Mine v2", "spec": SIMPLE}).json()
    assert upd["name"] == "Mine v2"
    assert any(x["id"] == s["id"] for x in client.get("/api/strategies", headers=H).json()["strategies"])
    assert client.delete(f"/api/strategies/{s['id']}", headers=H).status_code == 204


def test_deploy_requires_pro(client, paid_user, admin_user):
    assert client.post("/api/fleet/deploy", headers=paid_user["headers"],
                       json={"ea_id": "fx-sniper"}).status_code == 402
    r = client.post("/api/fleet/deploy", headers=admin_user["headers"],
                    json={"ea_id": "fx-sniper", "risk_pct": 0.5})
    assert r.status_code == 201
    d = r.json()
    assert d["symbol"] == "EURUSD" and d["status"] == "active"
    H = admin_user["headers"]
    assert client.post(f"/api/fleet/{d['id']}/pause", headers=H).json()["status"] == "paused"
    assert client.post(f"/api/fleet/{d['id']}/resume", headers=H).json()["status"] == "active"
    assert client.delete(f"/api/fleet/{d['id']}", headers=H).json()["stopped"] == d["id"]
    assert all(x["id"] != d["id"] for x in client.get("/api/fleet", headers=H).json()["deployments"])


# ----------------------------- runner -----------------------------

def _bars(n, px=1.10, t0=1_700_000_000):
    return [{"time": t0 + i * 3600, "open": px, "high": px + 0.0008, "low": px - 0.0008,
             "close": px} for i in range(n)]


@pytest.fixture
def fleet_env(client, admin_user, monkeypatch):
    """A deployment of SIMPLE on EURUSD with controllable candles and price."""
    db = SessionLocal()
    user = db.get(User, admin_user["user_id"])
    d = EADeployment(user_id=user.id, name="Test long", symbol="EURUSD", timeframe="H1",
                     spec=json.dumps(E.validate_spec(SIMPLE)))
    db.add(d)
    db.commit()
    feed = {"candles": _bars(320), "price": 1.10}

    async def fake_candles(symbol, tf, count=200):
        return feed["candles"], "twelvedata"

    async def fake_price(symbol):
        return feed["price"]

    monkeypatch.setattr(live_analysis, "fetch_candles", fake_candles)
    monkeypatch.setattr(market_service, "get_price", fake_price)
    yield db, user, d, feed
    db.close()


def test_runner_opens_then_stops_out_with_the_backtest_rules(fleet_env):
    db, user, d, feed = fleet_env
    out = run(fleet_service.run_deployment(db, user, d))
    db.commit()
    assert out["in_position"] and "opened long" in out["actions"][0]
    pos = json.loads(d.state)["position"]
    assert pos["stop"] < 1.10 < pos["tp"]
    # same bar again: nothing new happens
    assert run(fleet_service.run_deployment(db, user, d))["actions"] == []
    # a new closed bar trades through the stop
    t = feed["candles"][-1]["time"] + 3600
    feed["candles"] = feed["candles"] + [
        {"time": t, "open": 1.10, "high": 1.1005, "low": pos["stop"] - 0.001, "close": 1.0975},
        {"time": t + 3600, "open": 1.0975, "high": 1.098, "low": 1.097, "close": 1.0975}]
    feed["price"] = 1.0975
    out = run(fleet_service.run_deployment(db, user, d))
    db.commit()
    assert any("closed long (stop)" in a for a in out["actions"])
    trade = db.query(EAFleetTrade).filter(EAFleetTrade.deployment_id == d.id).one()
    assert trade.reason == "stop" and trade.pnl < 0 and d.trades == 1


def test_runner_detects_a_position_closed_outside_the_fleet(fleet_env, client, admin_user):
    db, user, d, feed = fleet_env
    run(fleet_service.run_deployment(db, user, d))
    db.commit()
    units = json.loads(d.state)["position"]["fills"][0][1]
    from backend.services.execution_service import get_broker
    run(get_broker().place_order(db, user, "EURUSD", "sell", units, "market"))   # manual close
    t = feed["candles"][-1]["time"] + 3600
    feed["candles"] = feed["candles"] + [{"time": t, "open": 1.10, "high": 1.1001,
                                          "low": 1.0999, "close": 1.10}] * 2
    out = run(fleet_service.run_deployment(db, user, d))
    db.commit()
    assert any("(external)" in a for a in out["actions"])
    # it did not send another sell that would have opened a short
    held = run(get_broker().get_positions(db, user))
    assert not any(p["symbol"] == "EURUSD" and p["side"] == "short" for p in held)


def test_runner_refuses_live_brokers_by_default(fleet_env, monkeypatch):
    db, user, d, feed = fleet_env

    class LiveBroker:
        name, is_live = "oanda", True

    monkeypatch.setattr(fleet_service, "get_broker", lambda: LiveBroker())
    monkeypatch.setattr(settings, "FLEET_ALLOW_LIVE", False)
    out = run(fleet_service.run_deployment(db, user, d))
    assert "skipped" in out and "FLEET_ALLOW_LIVE" in out["skipped"]


def test_run_cycle_survives_a_failing_deployment(fleet_env, monkeypatch):
    db, user, d, feed = fleet_env

    async def boom(*a, **k):
        raise RuntimeError("vendor exploded")

    monkeypatch.setattr(live_analysis, "fetch_candles", boom)
    res = run(fleet_service.run_cycle(db, user_id=user.id))
    assert any(r.get("error") for r in res["results"])
    db.refresh(d)
    assert d.last_message.startswith("error")
