"""
VoltexAI AI Copilot — the tools Claude can call.

Analysis tools wrap live_analysis (real candles when a data key is configured,
labelled otherwise). Account tools read the signed-in trader's broker book.

Execution is deliberately split in two:
  * `propose_trade` builds a fully sized, risk-checked TradeProposal and stores
    it as *pending*. It never sends an order.
  * The trader confirms it in the UI (POST /api/copilot/proposals/{id}/confirm);
    only that endpoint talks to the broker, after re-checking plan, KYC, expiry
    and risk limits. Claude has no tool that places an order.

Tool inputs stream eagerly (eager_input_streaming), so the API does not validate
them; every input is checked against its schema here before a tool runs.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from math import isfinite
from typing import Any, Callable

from sqlalchemy.orm import Session

from ..config import settings
from ..data import instruments, news_events
from ..models import TradeProposal, User
from . import live_analysis, market_service

logger = logging.getLogger(__name__)

_TF = list(live_analysis.TIMEFRAMES)
_SYMBOL = {"type": "string", "description": "Instrument, e.g. EURUSD, XAUUSD (gold), US30, NAS100, BTCUSD."}


def _obj(props: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": props, "required": required,
            "additionalProperties": False}


# --------------------------------------------------------------------------
# Tool definitions (order is fixed so the tools prefix stays cacheable)
# --------------------------------------------------------------------------
TOOLS: list[dict] = [
    {"name": "get_market_snapshot",
     "description": "Latest bid/ask, daily change and range for up to 10 instruments. "
                    "Use for 'where is X trading' and before quoting any price.",
     "input_schema": _obj({"symbols": {"type": "array", "items": {"type": "string"},
                                       "minItems": 1, "maxItems": 10}}, ["symbols"])},
    {"name": "get_price_history",
     "description": "Recent OHLC candles plus range, change % and ATR for one instrument "
                    "and timeframe. Use to read structure or volatility directly.",
     "input_schema": _obj({"symbol": _SYMBOL, "timeframe": {"type": "string", "enum": _TF},
                           "bars": {"type": "integer", "minimum": 10, "maximum": 120}},
                          ["symbol", "timeframe"])},
    {"name": "technical_signal",
     "description": "VoltexAI quant engine on one timeframe: direction, A+..C grade, "
                    "entry/stop/TP1-3, R:R, confluence factors, indicators, ICT liquidity "
                    "context and any high-impact news warning.",
     "input_schema": _obj({"symbol": _SYMBOL, "timeframe": {"type": "string", "enum": _TF}},
                          ["symbol", "timeframe"])},
    {"name": "top_down_analysis",
     "description": "Multi-timeframe top-down read. mode 'day' = D1 bias -> H1 entry; "
                    "'intraday' = H4 bias -> M15 entry. Returns TRADE only when both "
                    "timeframes agree, else WAIT with the reason. Start here for any "
                    "'should I trade X' question.",
     "input_schema": _obj({"symbol": _SYMBOL,
                           "mode": {"type": "string", "enum": ["day", "intraday"]}},
                          ["symbol"])},
    {"name": "chart_pattern",
     "description": "Detects the dominant chart pattern (double/triple top-bottom, head & "
                    "shoulders, triangles, flags, channels, trend continuation) with its "
                    "neckline, support/resistance and a pattern trade plan.",
     "input_schema": _obj({"symbol": _SYMBOL, "timeframe": {"type": "string", "enum": _TF}},
                          ["symbol", "timeframe"])},
    {"name": "pattern_confluence",
     "description": "Pattern read on M15, H1, H4 and D1 at once, with an overall bias and "
                    "how many timeframes agree.",
     "input_schema": _obj({"symbol": _SYMBOL}, ["symbol"])},
    {"name": "liquidity_assessment",
     "description": "ICT liquidity map: buy-side/sell-side pools, premium/discount zone, "
                    "draw on liquidity, recent stop sweeps, news proximity and a 0-10 "
                    "liquidity score for an optional LONG/SHORT idea.",
     "input_schema": _obj({"symbol": _SYMBOL, "timeframe": {"type": "string", "enum": _TF},
                           "direction": {"type": "string", "enum": ["LONG", "SHORT"]}},
                          ["symbol", "timeframe"])},
    {"name": "scan_setups",
     "description": f"Scores a watchlist (max {live_analysis.SCAN_LIMIT} symbols; default "
                    "majors, gold, indices, BTC, oil) and returns actionable setups at or "
                    "above min_grade, best first.",
     "input_schema": _obj({"timeframe": {"type": "string", "enum": _TF},
                           "min_grade": {"type": "string", "enum": ["A+", "A", "B", "C"]},
                           "symbols": {"type": "array", "items": {"type": "string"},
                                       "maxItems": live_analysis.SCAN_LIMIT}},
                          ["timeframe"])},
    {"name": "market_sentiment",
     "description": "Cross-asset sentiment: fear/greed reading and bullish/bearish balance "
                    "by asset class.",
     "input_schema": _obj({}, [])},
    {"name": "economic_calendar",
     "description": "Upcoming high-impact economic events (NFP, CPI, FOMC...) with "
                    "currency, impact and countdown.",
     "input_schema": _obj({"days": {"type": "integer", "minimum": 1, "maximum": 7}}, [])},
    {"name": "get_account",
     "description": "The trader's broker account: balance, equity, P&L, and whether it is "
                    "paper, practice or live money.",
     "input_schema": _obj({}, [])},
    {"name": "get_open_positions",
     "description": "The trader's open positions with live unrealised P&L.",
     "input_schema": _obj({}, [])},
    {"name": "calculate_position_size",
     "description": "Units to trade so that a stop-out loses risk_percent of current "
                    "equity, with the USD amount at risk.",
     "input_schema": _obj({"symbol": _SYMBOL, "entry": {"type": "number"},
                           "stop_loss": {"type": "number"},
                           "risk_percent": {"type": "number", "minimum": 0.1, "maximum": 5}},
                          ["symbol", "entry", "stop_loss", "risk_percent"])},
    {"name": "show_on_chart",
     "description": "Points the trader's chart at a symbol/timeframe and draws price "
                    "levels (entry, stop, targets, liquidity, support/resistance). Use "
                    "whenever you discuss specific levels so the trader can see them.",
     "input_schema": _obj({
         "symbol": _SYMBOL, "timeframe": {"type": "string", "enum": _TF},
         "levels": {"type": "array", "maxItems": 12, "items": _obj({
             "price": {"type": "number"},
             "label": {"type": "string", "maxLength": 40},
             "kind": {"type": "string",
                      "enum": ["entry", "sl", "tp", "level", "liquidity"]}},
             ["price", "label", "kind"])}},
         ["symbol", "timeframe"])},
    {"name": "propose_trade",
     "description": "Prepare a trade for the trader to review. The server sizes it from "
                    "risk_percent of equity, runs a pre-trade checklist and shows a "
                    "confirm card. It does NOT place an order: the trader must press "
                    "Confirm. Only propose after analysis supports it, always with a stop.",
     "input_schema": _obj({
         "symbol": _SYMBOL,
         "side": {"type": "string", "enum": ["buy", "sell"]},
         "order_type": {"type": "string", "enum": ["market", "limit"]},
         "entry": {"type": "number", "description": "Expected fill (market) or limit price."},
         "stop_loss": {"type": "number"},
         "take_profit": {"type": "number"},
         "risk_percent": {"type": "number", "minimum": 0.1, "maximum": 5},
         "timeframe": {"type": "string", "enum": _TF},
         "grade": {"type": "string", "enum": ["A+", "A", "B", "C"]},
         "rationale": {"type": "string", "maxLength": 1200,
                       "description": "Why this trade: the evidence from your tool calls."}},
         ["symbol", "side", "order_type", "entry", "stop_loss", "take_profit",
          "risk_percent", "timeframe", "rationale"])},
]

TOOL_NAMES = [t["name"] for t in TOOLS]


def api_tools() -> list[dict]:
    """Tool definitions as sent to the Messages API (streamed eagerly)."""
    return [{**t, "eager_input_streaming": True} for t in TOOLS]


# --------------------------------------------------------------------------
# Input validation (the API does not validate eagerly streamed inputs)
# --------------------------------------------------------------------------
_PY_TYPES = {"string": str, "array": list, "object": dict, "boolean": bool}


def validate(schema: dict, value: Any, path: str = "input") -> list[str]:
    """Check `value` against the subset of JSON Schema used in TOOLS."""
    errs: list[str] = []
    t = schema.get("type")
    if t == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
            return [f"{path} must be a number"]
    elif t == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            return [f"{path} must be an integer"]
    elif t in _PY_TYPES and not isinstance(value, _PY_TYPES[t]):
        return [f"{path} must be a {t}"]
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path} must be one of {schema['enum']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errs.append(f"{path} must be >= {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errs.append(f"{path} must be <= {schema['maximum']}")
    if isinstance(value, str) and len(value) > schema.get("maxLength", 10_000):
        errs.append(f"{path} is longer than {schema['maxLength']} characters")
    if t == "array":
        if len(value) < schema.get("minItems", 0):
            errs.append(f"{path} needs at least {schema['minItems']} item(s)")
        if len(value) > schema.get("maxItems", 10_000):
            errs.append(f"{path} allows at most {schema['maxItems']} item(s)")
        for i, item in enumerate(value):
            errs += validate(schema.get("items", {}), item, f"{path}[{i}]")
    if t == "object":
        props = schema.get("properties", {})
        for k in schema.get("required", []):
            if k not in value:
                errs.append(f"{path}.{k} is required")
        for k, v in value.items():
            if k not in props:
                if schema.get("additionalProperties") is False:
                    errs.append(f"{path}.{k} is not an allowed field")
                continue
            errs += validate(props[k], v, f"{path}.{k}")
    return errs


_SCHEMAS = {t["name"]: t["input_schema"] for t in TOOLS}


# --------------------------------------------------------------------------
# Execution context
# --------------------------------------------------------------------------
@dataclass
class ToolContext:
    db: Session
    user: User
    conversation_id: int | None = None
    emit: Callable[[dict], None] = lambda _e: None     # UI side-channel (chart, proposal)
    data_sources: set = field(default_factory=set)


async def _account(ctx: ToolContext) -> dict:
    from .execution_service import get_broker
    broker = get_broker()
    acc = await broker.get_account(ctx.db, ctx.user)
    mode = "live" if getattr(broker, "is_live", False) else (
        "practice" if broker.name in ("oanda", "alpaca", "router") else "paper")
    return {**acc, "broker": broker.name, "account_mode": mode}


def _equity(acc: dict) -> float:
    for k in ("equity", "balance", "cash", "cash_balance"):
        v = acc.get(k)
        if isinstance(v, (int, float)) and v > 0:
            return float(v)
    return 0.0


# --------------------------------------------------------------------------
# Pre-trade checklist
# --------------------------------------------------------------------------
def _check(name: str, ok: bool, detail: str, blocking: bool = False) -> dict:
    return {"check": name, "ok": bool(ok), "detail": detail, "blocking": bool(blocking and not ok)}


async def build_checklist(args: dict, *, current_price: float | None, data_source: str,
                          is_live: bool) -> tuple[list[dict], float | None]:
    side, entry, sl, tp = args["side"], args["entry"], args["stop_loss"], args["take_profit"]
    risk_pct = args["risk_percent"]
    sl_ok = sl < entry if side == "buy" else sl > entry
    tp_ok = tp > entry if side == "buy" else tp < entry
    risk = abs(entry - sl)
    rr = round(abs(tp - entry) / risk, 2) if risk > 0 and tp_ok else None
    cap = settings.COPILOT_MAX_RISK_PCT
    checks = [
        _check("Stop loss on the correct side", sl_ok,
               f"Stop {sl} is {'below' if sl < entry else 'above'} entry {entry}.", blocking=True),
        _check("Take profit on the correct side", tp_ok,
               f"Target {tp} vs entry {entry}.", blocking=True),
        _check(f"Risk within {cap}% cap", risk_pct <= cap,
               f"{risk_pct}% of equity at risk.", blocking=True),
        _check("Reward:risk of at least 1.5", rr is not None and rr >= 1.5,
               f"R:R {rr if rr is not None else 'n/a'}."),
    ]
    if current_price:
        drift = abs(entry - current_price)
        near = drift <= max(risk * 0.5, current_price * 0.0005)
        if args["order_type"] == "market":
            checks.append(_check("Entry close to the live price", near,
                                 f"Live {current_price}, planned entry {entry}. "
                                 + ("" if near else "Use a limit order or re-plan.")))
        else:
            ahead = entry < current_price if side == "buy" else entry > current_price
            checks.append(_check("Limit price is a pullback, not a chase", ahead,
                                 f"Live {current_price}, limit {entry}."))
    alert = news_events.symbol_alert(args["symbol"])
    checks.append(_check("No high-impact news imminent", not alert,
                         (f"{alert.get('event')} {alert.get('countdown') or 'now'}"
                          if alert else "Clear.")))
    real = data_source not in ("synthetic", "", None) and "synthetic" not in data_source
    checks.append(_check("Levels computed from real market data", real,
                         ("Real candles." if real else
                          "Simulated feed — add a market-data key before trading real money."),
                         blocking=is_live))
    return checks, rr


async def _propose_trade(args: dict, ctx: ToolContext) -> dict:
    sym = live_analysis.normalize_symbol(args["symbol"])
    if not instruments.get_instrument(sym):
        return {"error": f"Unknown symbol '{args['symbol']}'."}
    args = {**args, "symbol": sym}
    acc = await _account(ctx)
    equity = _equity(acc)
    if equity <= 0:
        return {"error": "Could not read account equity; cannot size the trade."}
    risk_amount = equity * args["risk_percent"] / 100
    paper = acc["broker"] == "paper"
    size = await live_analysis.position_size(sym, args["entry"], args["stop_loss"],
                                             risk_amount, paper_accounting=paper)
    if size.get("error"):
        return size
    size_note = None
    if paper:
        size, size_note = _cap_to_buying_power(size, args, acc, equity)
    if size["units"] <= 0:
        return {"error": "Position size rounds to zero at this risk and stop distance; "
                         "widen risk or tighten the stop."}
    price = await market_service.get_price(sym)
    _, src = await live_analysis.fetch_candles(sym, args["timeframe"], 200)
    is_live = acc["account_mode"] == "live"
    checklist, rr = await build_checklist(args, current_price=price, data_source=src,
                                          is_live=is_live)
    if size_note:
        checklist.append(_check("Fits the paper account's buying power", False, size_note))
    blocked = [c["check"] for c in checklist if c["blocking"]]
    if blocked:
        return {"rejected": True, "reasons": blocked, "checklist": checklist,
                "note": "Fix these and propose again; nothing was saved."}

    risk_pct = round(size["risk_amount_usd"] / equity * 100, 2)
    p = TradeProposal(
        user_id=ctx.user.id, conversation_id=ctx.conversation_id, symbol=sym,
        side=args["side"], order_type=args["order_type"], qty=size["units"],
        entry=args["entry"],
        limit_price=args["entry"] if args["order_type"] == "limit" else None,
        stop_loss=args["stop_loss"], take_profit=args["take_profit"],
        risk_percent=risk_pct, risk_amount=size["risk_amount_usd"],
        reward_risk=rr, timeframe=args["timeframe"], grade=args.get("grade"),
        rationale=args["rationale"], checklist=json.dumps(checklist), data_source=src,
        broker=acc["broker"], is_live=1 if is_live else 0,
        expires_at=datetime.utcnow() + timedelta(minutes=settings.COPILOT_PROPOSAL_TTL_MIN),
    )
    ctx.db.add(p)
    ctx.db.commit()
    ctx.db.refresh(p)
    card = proposal_dict(p)
    ctx.emit({"type": "proposal", "proposal": card})
    return {"proposal_id": p.id, "status": "pending — waiting for the trader to confirm",
            "units": p.qty, "risk_amount_usd": p.risk_amount, "reward_risk": rr,
            "account_mode": acc["account_mode"], "checklist": checklist,
            "expires_in_minutes": settings.COPILOT_PROPOSAL_TTL_MIN}


def _cap_to_buying_power(size: dict, args: dict, acc: dict,
                         equity: float) -> tuple[dict, str | None]:
    """The paper broker is unleveraged: a buy must fit in cash and a short in the
    starting balance. Shrink the size to fit and say what the risk became."""
    entry = float(args["entry"])
    room = (acc.get("cash") or 0.0) if args["side"] == "buy" else \
        (acc.get("starting_balance") or equity)
    max_units = room * 0.98 / entry if entry > 0 else 0.0
    if size["units"] <= max_units:
        return size, None
    inst = instruments.get_instrument(size["symbol"]) or {}
    units = float(int(max_units)) if inst.get("asset_class") == "forex" else round(max_units, 4)
    per_unit = size["risk_amount_usd"] / size["units"] if size["units"] else 0.0
    capped = {**size, "units": units, "risk_amount_usd": round(units * per_unit, 2)}
    pct = round(capped["risk_amount_usd"] / equity * 100, 2) if equity else 0.0
    return capped, (f"Paper accounts are unleveraged, so the size was cut to {units} units "
                    f"(${capped['risk_amount_usd']} or {pct}% at risk).")


def proposal_dict(p: TradeProposal) -> dict:
    return {
        "id": p.id, "symbol": p.symbol, "side": p.side, "order_type": p.order_type,
        "qty": p.qty, "entry": p.entry, "stop_loss": p.stop_loss,
        "take_profit": p.take_profit, "risk_percent": p.risk_percent,
        "risk_amount": p.risk_amount, "reward_risk": p.reward_risk,
        "timeframe": p.timeframe, "grade": p.grade, "rationale": p.rationale,
        "checklist": json.loads(p.checklist or "[]"), "data_source": p.data_source,
        "status": p.status, "broker": p.broker, "is_live": bool(p.is_live),
        "order_ref": p.order_ref, "error": p.error,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "expires_at": p.expires_at.isoformat() if p.expires_at else None,
    }


# --------------------------------------------------------------------------
# Dispatcher
# --------------------------------------------------------------------------
async def run_tool(name: str, args: Any, ctx: ToolContext) -> tuple[dict, bool]:
    """Run one tool. Returns (result, is_error). Never raises."""
    schema = _SCHEMAS.get(name)
    if schema is None:
        return {"error": f"Unknown tool '{name}'."}, True
    if not isinstance(args, dict):
        return {"INVALID_JSON": json.dumps(args, default=str)[:500]}, True
    problems = validate(schema, args)
    if problems:
        return {"INVALID_INPUT": problems}, True
    try:
        result = await _dispatch(name, args, ctx)
    except Exception as e:      # a tool failure is reported to Claude, not raised
        logger.exception("Copilot tool %s failed", name)
        return {"error": f"{name} failed: {e}"}, True
    if isinstance(result, dict) and result.get("data_source"):
        ctx.data_sources.add(str(result["data_source"]))
    return result, bool(isinstance(result, dict) and result.get("error"))


async def _dispatch(name: str, a: dict, ctx: ToolContext) -> dict:
    L = live_analysis
    if name == "get_market_snapshot":
        return await L.market_snapshot(a["symbols"])
    if name == "get_price_history":
        return await L.price_history(a["symbol"], a["timeframe"], a.get("bars", 48))
    if name == "technical_signal":
        return await L.technical_signal(a["symbol"], a["timeframe"])
    if name == "top_down_analysis":
        return await L.top_down(a["symbol"], a.get("mode", "day"))
    if name == "chart_pattern":
        return await L.chart_pattern(a["symbol"], a["timeframe"])
    if name == "pattern_confluence":
        return await L.pattern_confluence(a["symbol"])
    if name == "liquidity_assessment":
        return await L.liquidity_read(a["symbol"], a["timeframe"], a.get("direction"))
    if name == "scan_setups":
        return await L.scan_setups(a["timeframe"], a.get("symbols"), a.get("min_grade", "B"))
    if name == "market_sentiment":
        return L.market_sentiment()
    if name == "economic_calendar":
        return L.upcoming_news(a.get("days", 2))
    if name == "get_account":
        return await _account(ctx)
    if name == "get_open_positions":
        from .execution_service import get_broker
        return {"positions": await get_broker().get_positions(ctx.db, ctx.user)}
    if name == "calculate_position_size":
        acc = await _account(ctx)
        equity = _equity(acc)
        if a["risk_percent"] > settings.COPILOT_MAX_RISK_PCT:
            return {"error": f"risk_percent exceeds the {settings.COPILOT_MAX_RISK_PCT}% cap."}
        out = await L.position_size(a["symbol"], a["entry"], a["stop_loss"],
                                    equity * a["risk_percent"] / 100,
                                    paper_accounting=acc["broker"] == "paper")
        return {**out, "equity": round(equity, 2), "risk_percent": a["risk_percent"]}
    if name == "show_on_chart":
        sym = L.normalize_symbol(a["symbol"])
        if not instruments.get_instrument(sym):
            return {"error": f"Unknown symbol '{a['symbol']}'."}
        ctx.emit({"type": "chart", "symbol": sym, "timeframe": a["timeframe"],
                  "levels": a.get("levels", [])})
        return {"shown": True, "symbol": sym, "timeframe": a["timeframe"],
                "levels": len(a.get("levels", []))}
    if name == "propose_trade":
        return await _propose_trade(a, ctx)
    return {"error": f"Tool '{name}' is not implemented."}
