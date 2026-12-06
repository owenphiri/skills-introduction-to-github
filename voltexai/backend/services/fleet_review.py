"""
Daily EA Fleet review: the engine trades, Claude explains.

`facts()` gathers the last 24 hours of a trader's fleet activity and computes
risk flags in code. `review()` asks Claude to describe those facts in plain
English (services/ai_writer), with a template when Claude is unavailable.
Reviews are cached by their facts, so an unchanged day costs one AI call.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..config import settings
from ..models import EADeployment, EAFleetTrade, User
from . import ai_writer
from .execution_service import get_broker

STALE_AFTER = timedelta(hours=2)        # active deployment not run for this long
STREAK = 3                              # consecutive losses that raise a flag
DAY_LOSS_R = -3.0                       # net R over the window that raises a flag

_CACHE: dict[str, dict] = {}
_CACHE_MAX = 500

TASK = ("Write today's EA Fleet review for this trader: what the fleet did in the "
        "last 24 hours, how it went, and what each risk flag means and what they can "
        "check or change (pause a deployment, lower risk, review it in the backtester). "
        "If nothing traded, say so briefly.")


def _err_like(msg: str | None) -> bool:
    m = (msg or "").lower()
    return any(w in m for w in ("error", "failed", "refuses", "only trades", "no live price",
                                "could not"))


def facts(db: Session, user: User, hours: int = 24) -> dict:
    now = datetime.utcnow()
    since = now - timedelta(hours=hours)
    all_deps = db.query(EADeployment).filter(EADeployment.user_id == user.id).all()
    deps = [d for d in all_deps if d.status != "stopped"]
    trades = (db.query(EAFleetTrade)
                .filter(EAFleetTrade.user_id == user.id, EAFleetTrade.closed_at >= since)
                .order_by(EAFleetTrade.closed_at).all())
    recent = (db.query(EAFleetTrade).filter(EAFleetTrade.user_id == user.id)
                .order_by(EAFleetTrade.closed_at.desc()).limit(STREAK).all())

    names = {d.id: d.name for d in all_deps}
    net_r = round(sum(t.r for t in trades), 2)
    flags: list[str] = []
    if len(recent) == STREAK and all(t.pnl <= 0 for t in recent):
        flags.append(f"The last {STREAK} fleet trades were all losses.")
    if trades and net_r <= DAY_LOSS_R:
        flags.append(f"Net result over {hours}h is {net_r}R, at or below the {DAY_LOSS_R}R alert level.")
    for d in deps:
        if d.status == "active" and (not d.last_run_at or now - d.last_run_at > STALE_AFTER):
            flags.append(f"{d.name} is active but hasn't run in over "
                         f"{int(STALE_AFTER.total_seconds() // 3600)} hours; the fleet "
                         "schedule may not be running.")
        if d.status == "active" and _err_like(d.last_message):
            flags.append(f"{d.name} reported: {d.last_message}")
    if getattr(get_broker(), "is_live", False):
        flags.append("A live-money broker is connected.")
    from .data_providers import BINANCE_PAIRS        # crypto candles are live without a key
    simulated = (not (settings.TWELVEDATA_API_KEY or settings.ALPHAVANTAGE_API_KEY)
                 and any(d.symbol not in BINANCE_PAIRS for d in deps))
    if simulated:
        flags.append("No market-data key is set, so the fleet traded on simulated prices.")

    return {
        "window_hours": hours,
        "prices": "simulated" if simulated else "live market data",
        "broker": getattr(get_broker(), "name", "paper"),
        "deployments": [{"name": d.name, "market": f"{d.symbol} {d.timeframe}",
                         "status": d.status, "trades_all_time": d.trades,
                         "win_rate_all_time": round(d.wins / d.trades * 100) if d.trades else None,
                         "realized_pnl_all_time": round(d.realized_pnl, 2)} for d in deps],
        "trades": [{"ea": names.get(t.deployment_id, "EA"), "symbol": t.symbol, "side": t.side,
                    "entry": t.entry, "exit": t.exit, "pnl": round(t.pnl, 2), "r": round(t.r, 2),
                    "exit_reason": t.reason, "closed_at": t.closed_at.strftime("%Y-%m-%d %H:%M UTC")}
                   for t in trades],
        "totals": {"trades": len(trades), "wins": sum(1 for t in trades if t.pnl > 0),
                   "net_pnl": round(sum(t.pnl for t in trades), 2), "net_r": net_r},
        "risk_flags": flags,
    }


def _template(f: dict) -> str:
    t = f["totals"]
    if not f["deployments"]:
        return "You have no EA deployments yet. Deploy one from the EA Fleet page to get a daily review."
    lines = []
    if t["trades"]:
        lines.append(f"In the last {f['window_hours']} hours your fleet closed {t['trades']} "
                     f"trade(s): {t['wins']} win(s), net {t['net_pnl']:+.2f} ({t['net_r']:+.2f}R).")
    else:
        lines.append(f"Your fleet closed no trades in the last {f['window_hours']} hours.")
    if f["risk_flags"]:
        lines.append("Things to check: " + " ".join(f["risk_flags"]))
    else:
        lines.append("No risk flags.")
    lines.append(f"Prices: {f['prices']}. Broker: {f['broker']}.")
    return "\n\n".join(lines)


def review(db: Session, user: User, *, use_ai: bool = True,
           on_ai_call=None) -> dict:
    """The review for `user`. `on_ai_call` runs before a fresh Claude call (quota)."""
    f = facts(db, user)
    key = hashlib.sha256(json.dumps([user.id, f], sort_keys=True, default=str)
                         .encode()).hexdigest()
    if key in _CACHE:
        return _CACHE[key]
    text, ai, note = None, False, None
    if use_ai and ai_writer.configured() and f["deployments"]:
        try:
            if on_ai_call:
                on_ai_call()
            text = ai_writer.write(TASK, f, max_words=200)
            ai = text is not None
        except HTTPException as e:          # daily AI quota used up: plain summary instead
            note = str(e.detail)
    out = {"facts": f, "report": text or _template(f), "ai": ai, "note": note,
           "generated_at": datetime.utcnow().isoformat() + "Z"}
    if note:
        return out
    if len(_CACHE) >= _CACHE_MAX:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[key] = out
    return out
