"""
VoltexAI MCP server — market data, analysis engines, demo account, paper orders.

Run over stdio (how Claude Desktop / IDEs launch it):
    cd voltexai && python -m mcp_server.server

Or host it over HTTP so a remote client (e.g. a Claude custom connector) can
reach it:
    MCP_TRANSPORT=streamable-http FASTMCP_HOST=0.0.0.0 FASTMCP_PORT=8765 \
        python -m mcp_server.server
Put it behind your own authentication before exposing it publicly.

Install the SDK first:  pip install -r requirements-mcp.txt

READ-ONLY by design: quotes, candles and the symbol catalog only. No account
access, no orders. Those arrive in later phases behind the risk layer.
"""
# NOTE: do NOT add `from __future__ import annotations` here. FastMCP introspects
# each tool's parameter annotations at registration time and calls
# issubclass(annotation, Context); stringized annotations make that raise
# `TypeError: issubclass() arg 1 must be a class`. Real annotations (list[str]
# etc.) work natively on Python 3.10+.
import os

from . import tools
from . import account_tools
from . import order_tools
from . import analysis_tools

try:
    from mcp.server.fastmcp import FastMCP
except ModuleNotFoundError as exc:  # pragma: no cover - runtime guard
    raise SystemExit(
        "The MCP SDK isn't installed. From the voltexai/ directory run:\n"
        "    pip install -r requirements-mcp.txt\n"
    ) from exc

mcp = FastMCP(
    "voltexai-markets",
    instructions=(
        "VoltexAI trading tools (Phase 0-3). Market data: list_symbols, get_quote, "
        "get_quotes, get_candles. Analysis (same engines as the in-app AI Copilot; "
        "each result has data_source = real vendor candles or 'synthetic'): "
        "top_down_analysis, technical_signal, chart_pattern, pattern_confluence, "
        "liquidity_assessment, scan_setups, market_sentiment, economic_calendar, "
        "position_size. Account (read-only, demo): get_account, "
        "list_positions, get_account_summary. PAPER trading behind a risk layer: "
        "place_order, close_position, get_risk_status — these hit a simulated paper "
        "book (MCP_BROKER=paper), never real money, and every order is checked "
        "against operator-set limits (size, open positions, daily loss, symbol "
        "allowlist, kill switch). This server cannot trade a live account."
    ),
)


@mcp.tool()
async def list_symbols(asset_class: str = "all") -> dict:
    """List tradable symbols, optionally filtered by asset class
    (forex, metals, energy, indices, crypto, stocks, or 'all')."""
    return await tools.list_symbols(asset_class)


@mcp.tool()
async def get_quote(symbol: str) -> dict:
    """Get the latest quote for one symbol, e.g. 'EURUSD', 'XAUUSD', 'BTCUSD'."""
    return await tools.get_quote(symbol)


@mcp.tool()
async def get_quotes(symbols: list[str]) -> dict:
    """Get the latest quotes for up to 25 symbols in one call."""
    return await tools.get_quotes(symbols)


@mcp.tool()
async def get_candles(symbol: str, timeframe: str = "M15", count: int = 200) -> dict:
    """Get OHLC candles for a symbol. timeframe: M1, M5, M15, M30, H1, H4, D1.
    count: up to 500 (default 200)."""
    return await tools.get_candles(symbol, timeframe, count)


# --- Phase 1: read-only broker account (demo) -------------------------------

@mcp.tool()
async def get_account() -> dict:
    """Get the connected DEMO broker account: balance, currency, demo flag.
    Read-only. Requires a Deriv demo API token in the server environment."""
    return await account_tools.get_account()


@mcp.tool()
async def list_positions() -> dict:
    """List open positions on the connected DEMO broker account. Read-only."""
    return await account_tools.list_positions()


@mcp.tool()
async def get_account_summary() -> dict:
    """Account balance plus a roll-up of open positions (count, staked,
    open profit) in one call. Read-only, demo account."""
    return await account_tools.get_account_summary()


# --- Phase 2: paper trading behind the risk layer ---------------------------

@mcp.tool()
async def place_order(symbol: str, side: str, size: float) -> dict:
    """Open a PAPER position (no real money). side: 'buy' or 'sell'; size is
    notional units. The order is placed only if the risk layer approves it
    (size, open-position, daily-loss and allowlist limits, kill switch);
    otherwise it is rejected with reasons. Requires MCP_BROKER=paper."""
    return await order_tools.place_order(symbol, side, size)


@mcp.tool()
async def close_position(position_id: str) -> dict:
    """Close an open PAPER position by its id (e.g. 'P1') and realize its P/L.
    Requires MCP_BROKER=paper."""
    return await order_tools.close_position(position_id)


@mcp.tool()
async def get_risk_status() -> dict:
    """Show the active risk limits and how much of the daily-loss budget and
    open-position slots are used. Read-only."""
    return await order_tools.get_risk_status()


# --- Phase 3: analysis engines (read-only) ----------------------------------

@mcp.tool()
async def top_down_analysis(symbol: str, mode: str = "day") -> dict:
    """Multi-timeframe top-down verdict. mode 'day' = D1 bias -> H1 entry,
    'intraday' = H4 bias -> M15 entry. TRADE only when both timeframes agree."""
    return await analysis_tools.top_down_analysis(symbol, mode)


@mcp.tool()
async def technical_signal(symbol: str, timeframe: str = "H1") -> dict:
    """VoltexAI quant signal: direction, A+..C grade, entry/stop/TP1-3, R:R,
    confluence, indicators, ICT liquidity context and news warning."""
    return await analysis_tools.technical_signal(symbol, timeframe)


@mcp.tool()
async def chart_pattern(symbol: str, timeframe: str = "H1") -> dict:
    """Dominant chart pattern (double/triple top-bottom, head & shoulders,
    triangles, flags, channels...) with neckline and a pattern trade plan."""
    return await analysis_tools.chart_pattern(symbol, timeframe)


@mcp.tool()
async def pattern_confluence(symbol: str) -> dict:
    """Pattern read on M15, H1, H4 and D1 with an overall bias and agreement %."""
    return await analysis_tools.pattern_confluence(symbol)


@mcp.tool()
async def liquidity_assessment(symbol: str, timeframe: str = "M15",
                               direction: str = "") -> dict:
    """ICT liquidity map: pools, premium/discount, draw on liquidity, sweeps,
    news proximity; pass direction LONG or SHORT for a 0-10 liquidity score."""
    return await analysis_tools.liquidity_assessment(symbol, timeframe, direction or None)


@mcp.tool()
async def scan_setups(timeframe: str = "H1", symbols: list[str] | None = None,
                      min_grade: str = "B") -> dict:
    """Score up to 8 symbols (default watchlist if omitted) and return the
    actionable setups at or above min_grade (A+, A, B or C), best first."""
    return await analysis_tools.scan_setups(timeframe, symbols, min_grade)


@mcp.tool()
async def position_size(symbol: str, entry: float, stop_loss: float,
                        risk_amount: float) -> dict:
    """Units to trade so that a stop-out loses risk_amount USD."""
    return await analysis_tools.position_size(symbol, entry, stop_loss, risk_amount)


@mcp.tool()
async def market_sentiment() -> dict:
    """Cross-asset sentiment: fear/greed and bullish/bearish balance."""
    return analysis_tools.market_sentiment()


@mcp.tool()
async def economic_calendar(days: int = 2) -> dict:
    """Upcoming high-impact economic events with currency and countdown."""
    return analysis_tools.economic_calendar(days)


def main() -> None:
    transport = os.getenv("MCP_TRANSPORT", "stdio").strip().lower()
    if transport in ("http", "streamable-http"):
        mcp.run(transport="streamable-http")
    else:
        mcp.run()   # stdio transport


if __name__ == "__main__":
    main()
