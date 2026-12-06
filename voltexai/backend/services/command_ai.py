"""
VoltexAI command bar — Claude turns free text into one app action.

The browser parses common commands itself. Anything it can't place is sent here:
Claude must answer with JSON that matches ACTION_SCHEMA (structured output), so
the only possible outcomes are actions the app knows how to run. The result is
then checked again here (symbol, route, EA, timeframe) before it goes back.

This never executes anything. Trading intents become a Copilot request, which
in turn can only produce a proposal the trader confirms.
"""
from __future__ import annotations

import json
import logging

import anthropic
from anthropic import AsyncAnthropic

from ..config import settings
from ..data import ea_strategies, instruments
from . import live_analysis

logger = logging.getLogger(__name__)

FALLBACK_BETA = "server-side-fallback-2026-07-01"

INTENTS = ["navigate", "chart", "topdown", "patterns", "backtest", "deploy", "trade",
           "quote", "news", "run_fleet", "ask_copilot", "unknown"]
TIMEFRAMES = ["M5", "M15", "M30", "H1", "H4", "D1"]

# route -> what lives there (the model picks from these; nothing else navigates)
ROUTES = {
    "/dashboard": "command centre overview", "/copilot": "AI Copilot chat with charts",
    "/markets": "live prices for all markets", "/signals": "quant trade signals",
    "/pro-signals": "VIP pro signals", "/scanner": "market scanner and arbitrage",
    "/patterns": "chart patterns", "/topdown": "top-down multi-timeframe analysis",
    "/sentiment": "market sentiment", "/trade": "trade desk: place and manage orders",
    "/journal": "trade journal", "/reconciliation": "account reconciliation",
    "/eas": "EA fleet of trading robots", "/strategy-builder": "build and backtest strategies",
    "/autopilot": "Autopilot (coming soon): connect an MT5 account, waitlist",
    "/desk": "trading desk: watchlist, live chart, signal, risk-sized ticket, positions",
    "/terminal": "AI terminal chat", "/vision": "chart image analysis",
    "/calculators": "trading calculators", "/academy": "trading courses",
    "/live": "live sessions", "/community": "community", "/competition": "trading competition",
    "/prop-firms": "prop firm directory", "/brokers": "broker directory",
    "/aum": "managed funds", "/store": "store", "/coin": "Voltex Coin wallet",
    "/pricing": "plans and pricing", "/account": "account and subscription",
    "/kyc": "identity verification", "/referrals": "referral programme",
    "/resources": "resources and economic calendar", "/products": "product ecosystem",
    "/support": "help and support", "/faq": "frequently asked questions",
    "/risk-disclosure": "risk disclosure", "/about": "about the company",
}

_nullable = lambda schema: {"anyOf": [schema, {"type": "null"}]}  # noqa: E731

ACTION_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["intent", "route", "symbol", "timeframe", "ea_id", "side", "mode",
                 "risk_percent", "question", "explanation"],
    "properties": {
        "intent": {"type": "string", "enum": INTENTS},
        "route": _nullable({"type": "string", "enum": list(ROUTES)}),
        "symbol": _nullable({"type": "string"}),
        "timeframe": _nullable({"type": "string", "enum": TIMEFRAMES}),
        "ea_id": _nullable({"type": "string", "enum": list(ea_strategies.PRESETS)}),
        "side": _nullable({"type": "string", "enum": ["buy", "sell"]}),
        "mode": _nullable({"type": "string", "enum": ["day", "intraday"]}),
        "risk_percent": _nullable({"type": "number"}),
        "question": _nullable({"type": "string"}),
        "explanation": {"type": "string"},
    },
}

SYSTEM = f"""You turn one command typed into the VoltexAI trading platform's command bar \
into exactly one action. Reply only with the JSON the schema allows.

Intents:
- navigate: open a page. Set route to the closest page from this list: {json.dumps(ROUTES)}
- chart: show a market's chart (symbol, optional timeframe)
- topdown: top-down analysis of a market (symbol; mode "day" = D1->H1, "intraday" = H4->M15)
- patterns: chart-pattern read for a market (symbol, optional timeframe)
- backtest: backtest one of the fleet EAs (ea_id) or a described strategy, optionally on a \
symbol/timeframe
- deploy: deploy a fleet EA (ea_id) to the trader's fleet
- trade: the trader wants to buy or sell (side, symbol, optional risk_percent). This only \
prepares a proposal for them to confirm.
- quote: current price of one market
- news: economic calendar / upcoming high-impact news
- run_fleet: run the trader's deployed EAs now
- ask_copilot: an analytical question for the AI Copilot; put the question in "question"
- unknown: none of the above fits

Fleet EAs (ea_id): {json.dumps({k: v["spec"]["name"] for k, v in ea_strategies.PRESETS.items()})}
Symbols are platform tickers like EURUSD, GBPUSD, XAUUSD (gold), XAGUSD, WTIUSD (oil), \
US30, NAS100, SPX500, GER40, BTCUSD, ETHUSD, NQ, ES, USDZAR. Use null for anything not \
stated. "explanation" is one short sentence, in the user's language, saying what will happen."""

_client: AsyncAnthropic | None = None


def _get_client() -> AsyncAnthropic:
    global _client
    if _client is None:
        _client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY or None)
    return _client


class CommandError(Exception):
    pass


def _clean(action: dict, text: str = "") -> dict:
    """Re-check the model's choice against what the app actually has."""
    a = {k: action.get(k) for k in ACTION_SCHEMA["properties"]}
    if a["intent"] not in INTENTS:
        a["intent"] = "unknown"
    if a["route"] not in ROUTES:
        a["route"] = None
    if a["symbol"]:
        sym = live_analysis.normalize_symbol(a["symbol"])
        a["symbol"] = sym if instruments.get_instrument(sym) else None
    if a["timeframe"] not in TIMEFRAMES:
        a["timeframe"] = None
    if a["ea_id"] not in ea_strategies.PRESETS:
        a["ea_id"] = None
    if a["side"] not in ("buy", "sell"):
        a["side"] = None
    if a["mode"] not in ("day", "intraday"):
        a["mode"] = None
    rp = a["risk_percent"]
    a["risk_percent"] = rp if isinstance(rp, (int, float)) and 0.1 <= rp <= 5 else None
    a["question"] = (a["question"] or "")[:1000] or None
    a["explanation"] = str(a.get("explanation") or "")[:300]
    if a["intent"] in {"chart", "topdown", "patterns", "quote", "trade"} and not a["symbol"]:
        a["intent"] = "ask_copilot"          # let the Copilot ask which market
    if a["intent"] == "navigate" and not a["route"]:
        a["intent"] = "unknown"
    if a["intent"] in ("backtest", "deploy") and not a["ea_id"]:
        a["intent"], a["route"] = "navigate", "/strategy-builder" if a["intent"] == "backtest" else "/eas"
    if a["intent"] == "ask_copilot" and not a["question"]:
        a["question"] = text[:1000]
    return a


async def interpret(text: str) -> dict:
    if not settings.ANTHROPIC_API_KEY:
        raise CommandError("AI interpretation is not configured on this server.")
    params = dict(
        model=settings.CLAUDE_MODEL, max_tokens=2048,
        system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": text}],
        output_config={"effort": "low",
                       "format": {"type": "json_schema", "schema": ACTION_SCHEMA}},
    )
    client = _get_client()
    try:
        if settings.COPILOT_FALLBACKS:
            resp = await client.beta.messages.create(
                **params, betas=[FALLBACK_BETA], fallbacks="default")
        else:
            resp = await client.messages.create(**params)
    except anthropic.RateLimitError:
        raise CommandError("The AI service is rate-limited; try again in a minute.")
    except anthropic.APIStatusError as e:
        logger.error("command interpret failed: %s", e)
        raise CommandError(f"AI service error ({e.status_code}).")
    except anthropic.APIConnectionError:
        raise CommandError("Could not reach the AI service.")
    if resp.stop_reason == "refusal":
        raise CommandError("The AI declined to interpret that command.")
    text_out = "".join(getattr(b, "text", "") for b in resp.content
                       if getattr(b, "type", "") == "text")
    try:
        action = json.loads(text_out)
    except json.JSONDecodeError:
        raise CommandError("The AI reply could not be read; try rephrasing.")
    return _clean(action, text)
