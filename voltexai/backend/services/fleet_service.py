"""
VoltexAI EA Fleet runner — trades deployed strategies on the trader's account.

Each cycle, for every active deployment:
  1. fetch candles (real vendor data when configured) and drop the still-forming bar;
  2. manage an open position with the SAME rules the backtester uses — stop
     first, then target, then the time limit, then trailing and scale-in — bar by
     bar over the bars closed since the last run;
  3. if flat, evaluate `strategy_engine.signal_at` on the newest closed bar and
     open a position sized from risk % of equity, with stop and target attached
     where the broker supports it.

Safety rails:
  * live-money brokers are refused unless FLEET_ALLOW_LIVE=true;
  * before managing a position the runner checks the broker still holds it, so
    a position closed by the broker's own stop (or by hand) is never "closed"
    again, which would open an unintended opposite trade;
  * paper accounts are unleveraged, so size is capped to buying power.

Run it from the EA Fleet page ("Run fleet now"), POST /api/fleet/run, or on a
schedule with `python -m scripts.run_fleet`.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime

from sqlalchemy.orm import Session

from ..config import settings
from ..data import instruments
from ..models import EADeployment, EAFleetTrade, User
from . import live_analysis, market_service, strategy_engine as E
from .execution_service import get_broker

logger = logging.getLogger(__name__)

MIN_BARS = 230          # indicator warm-up (200 EMA) plus a margin


def _units(symbol: str, raw: float) -> float:
    inst = instruments.get_instrument(symbol) or {}
    return float(int(raw + 1e-6)) if inst.get("asset_class") == "forex" else round(raw, 4)


def _net_qty(positions: list[dict], symbol: str) -> float:
    q = 0.0
    for p in positions:
        if (p.get("symbol") or "").upper() == symbol:
            qty = float(p.get("qty") or 0)
            q += qty if p.get("side", "long") == "long" else -abs(qty)
    return q


def _fill_price(order: dict, fallback: float) -> float:
    for k in ("filled_price", "avg_fill_price", "price"):
        v = order.get(k)
        try:
            if v is not None and float(v) > 0:
                return float(v)
        except (TypeError, ValueError):
            continue
    return fallback


async def _open(db: Session, user: User, d: EADeployment, spec: dict, side: str,
                atr: float, broker, is_paper: bool) -> tuple[dict | None, str]:
    price = await market_service.get_price(d.symbol)
    if not price:
        return None, "no live price"
    stop, tp, dist = E.initial_levels(spec, side, price, atr)
    acc = await broker.get_account(db, user)
    equity = float(acc.get("equity") or acc.get("balance") or 0)
    if equity <= 0 or dist <= 0:
        return None, "could not size the trade"
    risk_amt = equity * spec["risk"]["risk_pct"] / 100
    units = risk_amt / spec["risk"]["max_entries"] / dist
    if is_paper:
        room = acc.get("cash") if side == "long" else acc.get("starting_balance", equity)
        units = min(units, (room or 0) * 0.98 / price)
    units = _units(d.symbol, units)
    if units <= 0:
        return None, "size rounds to zero"
    order = await broker.place_order(
        db, user, symbol=d.symbol, side="buy" if side == "long" else "sell", qty=units,
        order_type="market", note=f"fleet#{d.id} {d.name}"[:255],
        stop_loss=round(stop, market_service._dp(d.symbol)),
        take_profit=round(tp, market_service._dp(d.symbol)))
    fill = _fill_price(order, price)
    stop, tp, dist = E.initial_levels(spec, side, fill, atr)
    return ({"side": side, "fills": [[fill, units]], "stop": stop, "tp": tp,
             "dist": dist, "risk": risk_amt, "opened_at": datetime.utcnow().isoformat(),
             "bars": 0}, f"opened {side} {units} @ {fill}")


async def _close(db: Session, user: User, d: EADeployment, pos: dict, broker,
                 reason: str, price_hint: float | None) -> str:
    units = sum(u for _, u in pos["fills"])
    side = "sell" if pos["side"] == "long" else "buy"
    price = price_hint or await market_service.get_price(d.symbol) or pos["fills"][0][0]
    if reason != "external":
        order = await broker.place_order(db, user, symbol=d.symbol, side=side, qty=units,
                                         order_type="market",
                                         note=f"fleet#{d.id} exit {reason}"[:255])
        price = _fill_price(order, price)
    sign = 1 if pos["side"] == "long" else -1
    pnl = sum((price - p) * u * sign for p, u in pos["fills"])
    avg = sum(p * u for p, u in pos["fills"]) / units
    r = pnl / pos["risk"] if pos.get("risk") else 0.0
    db.add(EAFleetTrade(deployment_id=d.id, user_id=user.id, symbol=d.symbol,
                        side=pos["side"], units=units, entry=avg, exit=price,
                        pnl=round(pnl, 2), r=round(r, 3), reason=reason,
                        opened_at=datetime.fromisoformat(pos["opened_at"])))
    d.trades += 1
    d.wins += 1 if pnl > 0 else 0
    d.realized_pnl = round(d.realized_pnl + pnl, 2)
    return f"closed {pos['side']} ({reason}) pnl {pnl:+.2f}"


async def run_deployment(db: Session, user: User, d: EADeployment) -> dict:
    spec = json.loads(d.spec)
    state = json.loads(d.state or "{}")
    broker = get_broker()
    is_live = bool(getattr(broker, "is_live", False))
    if is_live and not settings.FLEET_ALLOW_LIVE:
        msg = "Live-money broker connected; the fleet only trades paper/practice " \
              "accounts unless FLEET_ALLOW_LIVE=true."
        d.last_message, d.last_run_at = msg, datetime.utcnow()
        return {"id": d.id, "skipped": msg}

    candles, src = await live_analysis.fetch_candles(d.symbol, d.timeframe, 400)
    closed = candles[:-1]
    if len(closed) < MIN_BARS:
        d.last_message, d.last_run_at = "not enough candle history", datetime.utcnow()
        return {"id": d.id, "skipped": d.last_message}
    ind = E.Indicators(closed)
    last_t = closed[-1]["time"]
    new_idx = [k for k, b in enumerate(closed) if b["time"] > state.get("last_bar", 0)]
    if not state.get("last_bar"):
        new_idx = new_idx[-1:]                 # first run: only the newest bar
    actions: list[str] = []
    pos = state.get("position")
    x = spec["exit"]

    if pos:
        held = _net_qty(await broker.get_positions(db, user), d.symbol)
        ours = sum(u for _, u in pos["fills"]) * (1 if pos["side"] == "long" else -1)
        if ours and held / ours < 0.5:         # broker no longer holds it
            actions.append(await _close(db, user, d, pos, broker, "external", None))
            pos = None
    if pos:
        long_ = pos["side"] == "long"
        for k in new_idx:
            b = closed[k]
            pos["bars"] = pos.get("bars", 0) + 1
            if (b["low"] <= pos["stop"]) if long_ else (b["high"] >= pos["stop"]):
                actions.append(await _close(db, user, d, pos, broker, "stop", None))
                pos = None
                break
            if (b["high"] >= pos["tp"]) if long_ else (b["low"] <= pos["tp"]):
                actions.append(await _close(db, user, d, pos, broker, "target", None))
                pos = None
                break
            if x["max_bars"] and pos["bars"] >= x["max_bars"]:
                actions.append(await _close(db, user, d, pos, broker, "time", None))
                pos = None
                break
            a = ind.atr(k)
            if x["trail_atr"] and a:
                trail = b["close"] - x["trail_atr"] * a if long_ else b["close"] + x["trail_atr"] * a
                pos["stop"] = max(pos["stop"], trail) if long_ else min(pos["stop"], trail)
        if pos and len(pos["fills"]) < spec["risk"]["max_entries"]:
            a, last_fill = ind.atr(len(closed) - 1), pos["fills"][-1][0]
            adverse = (last_fill - closed[-1]["close"]) if long_ else (closed[-1]["close"] - last_fill)
            if a and adverse >= spec["risk"]["spacing_atr"] * a:
                units = pos["fills"][0][1]
                order = await broker.place_order(
                    db, user, symbol=d.symbol, side="buy" if long_ else "sell", qty=units,
                    order_type="market", note=f"fleet#{d.id} add"[:255])
                fill = _fill_price(order, closed[-1]["close"])
                pos["fills"].append([fill, units])
                avg = sum(p * u for p, u in pos["fills"]) / sum(u for _, u in pos["fills"])
                pos["tp"] = avg + (1 if long_ else -1) * x["take_profit_r"] * pos["dist"]
                actions.append(f"added entry {len(pos['fills'])} @ {fill}")

    if not pos and last_t > state.get("last_signal_bar", 0):
        side = E.signal_at(spec, ind, len(closed) - 1)
        if side:
            pos, msg = await _open(db, user, d, spec, side, ind.atr(len(closed) - 1),
                                   broker, broker.name == "paper")
            actions.append(msg)
        state["last_signal_bar"] = last_t

    state.update(position=pos, last_bar=last_t, data_source=src)
    d.state = json.dumps(state)
    d.last_run_at = datetime.utcnow()
    d.last_message = ("; ".join(actions) if actions else
                      f"no action · {'in position' if pos else 'flat'} · data {src}")[:300]
    return {"id": d.id, "actions": actions, "in_position": bool(pos), "data_source": src}


async def run_cycle(db: Session, user_id: int | None = None) -> dict:
    """Run every active deployment (optionally for one user)."""
    q = db.query(EADeployment).filter(EADeployment.status == "active")
    if user_id is not None:
        q = q.filter(EADeployment.user_id == user_id)
    results = []
    for d in q.all():
        user = db.get(User, d.user_id)
        if not user:
            continue
        try:
            results.append(await run_deployment(db, user, d))
        except Exception as e:                 # one bad deployment never stops the fleet
            logger.exception("fleet deployment %s failed", d.id)
            d.last_message, d.last_run_at = f"error: {e}"[:300], datetime.utcnow()
            results.append({"id": d.id, "error": str(e)})
        db.commit()
    return {"ran": len(results), "results": results}


async def close_deployment_position(db: Session, user: User, d: EADeployment) -> str | None:
    state = json.loads(d.state or "{}")
    pos = state.get("position")
    if not pos:
        return None
    broker = get_broker()
    held = _net_qty(await broker.get_positions(db, user), d.symbol)
    ours = sum(u for _, u in pos["fills"]) * (1 if pos["side"] == "long" else -1)
    reason = "external" if ours and held / ours < 0.5 else "manual"
    msg = await _close(db, user, d, pos, broker, reason, None)
    state["position"] = None
    d.state = json.dumps(state)
    return msg


def deployment_dict(d: EADeployment) -> dict:
    state = json.loads(d.state or "{}")
    pos = state.get("position")
    return {
        "id": d.id, "ea_id": d.ea_id, "strategy_id": d.strategy_id, "name": d.name,
        "symbol": d.symbol, "timeframe": d.timeframe, "status": d.status,
        "trades": d.trades, "wins": d.wins,
        "win_rate": round(d.wins / d.trades * 100, 1) if d.trades else None,
        "realized_pnl": d.realized_pnl,
        "position": None if not pos else {
            "side": pos["side"], "entries": len(pos["fills"]),
            "units": sum(u for _, u in pos["fills"]),
            "entry": round(sum(p * u for p, u in pos["fills"]) /
                           sum(u for _, u in pos["fills"]), 6),
            "stop": round(pos["stop"], 6), "target": round(pos["tp"], 6),
            "opened_at": pos.get("opened_at")},
        "data_source": state.get("data_source"),
        "last_run_at": d.last_run_at.isoformat() if d.last_run_at else None,
        "last_message": d.last_message,
        "created_at": d.created_at.isoformat() if d.created_at else None,
    }
