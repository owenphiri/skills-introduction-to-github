"""
Phase 3 tool logic — the VoltexAI analysis engines over MCP.

These are the same functions the in-app AI Copilot calls (backend.services.
live_analysis), so an agent connected over MCP gets identical numbers to the
Copilot: real vendor candles when a market-data key is configured, the labelled
synthetic feed otherwise. Every result carries `data_source`.

Read-only: nothing here touches an account or places an order.
"""
from __future__ import annotations

from backend.services import live_analysis as L


async def _safe(coro) -> dict:
    try:
        return await coro
    except Exception as e:          # never raise into the MCP transport
        return {"error": f"analysis failed: {e}"}


async def technical_signal(symbol: str, timeframe: str = "H1") -> dict:
    return await _safe(L.technical_signal(symbol, timeframe))


async def top_down_analysis(symbol: str, mode: str = "day") -> dict:
    if mode not in ("day", "intraday"):
        return {"error": "mode must be 'day' (D1 -> H1) or 'intraday' (H4 -> M15)."}
    return await _safe(L.top_down(symbol, mode))


async def chart_pattern(symbol: str, timeframe: str = "H1") -> dict:
    return await _safe(L.chart_pattern(symbol, timeframe))


async def pattern_confluence(symbol: str) -> dict:
    return await _safe(L.pattern_confluence(symbol))


async def liquidity_assessment(symbol: str, timeframe: str = "M15",
                               direction: str | None = None) -> dict:
    return await _safe(L.liquidity_read(symbol, timeframe, direction))


async def scan_setups(timeframe: str = "H1", symbols: list[str] | None = None,
                      min_grade: str = "B") -> dict:
    return await _safe(L.scan_setups(timeframe, symbols, min_grade))


async def position_size(symbol: str, entry: float, stop_loss: float,
                        risk_amount: float) -> dict:
    return await _safe(L.position_size(symbol, entry, stop_loss, risk_amount))


def market_sentiment() -> dict:
    try:
        return L.market_sentiment()
    except Exception as e:
        return {"error": f"sentiment failed: {e}"}


def economic_calendar(days: int = 2) -> dict:
    try:
        return L.upcoming_news(days)
    except Exception as e:
        return {"error": f"calendar failed: {e}"}
