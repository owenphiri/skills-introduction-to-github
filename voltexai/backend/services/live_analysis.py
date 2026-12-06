"""
VoltexAI — live analysis layer (shared by the AI Copilot and the MCP server).

Every function here reads REAL vendor candles when a market-data provider is
configured (Twelve Data, then Alpha Vantage) and falls back to the reproducible
synthetic feed otherwise. Each result is stamped with `data_source`, so the AI
can tell the trader exactly what the numbers were computed from — a level shown
next to a TradingView chart is only meaningful if it came from real prices.

Free data tiers are rate-limited, so candles are cached per symbol/timeframe for
a short window that grows with the timeframe.

All functions return plain, JSON-able dicts and never raise for bad input; an
unknown symbol or timeframe comes back as {"error": ...}.
"""
from __future__ import annotations

import time

from ..config import settings
from ..data import instruments, news_events
from . import (chart_patterns, data_providers, liquidity, market_service,
               sentiment_service, signal_engine, topdown)

TIMEFRAMES = ("M1", "M5", "M15", "M30", "H1", "H4", "D1")
SCAN_LIMIT = 8                      # symbols per scan (protects data quotas)
DEFAULT_WATCHLIST = ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD",
                     "US30", "NAS100", "BTCUSD", "WTIUSD"]

_ALIASES = {
    "GOLD": "XAUUSD", "XAU": "XAUUSD", "SILVER": "XAGUSD", "XAG": "XAGUSD",
    "BTC": "BTCUSD", "BITCOIN": "BTCUSD", "ETH": "ETHUSD", "ETHEREUM": "ETHUSD",
    "SOL": "SOLUSD", "OIL": "WTIUSD", "WTI": "WTIUSD", "USOIL": "WTIUSD",
    "BRENT": "XBRUSD", "UKOIL": "XBRUSD", "DOW": "US30", "DJI": "US30",
    "NASDAQ": "NAS100", "NDX": "NAS100", "US100": "NAS100", "SPX": "SPX500",
    "SP500": "SPX500", "US500": "SPX500", "DAX": "GER40", "DE40": "GER40",
    "FTSE": "UK100", "NIKKEI": "JP225",
}

_TTL = {"M1": 30, "M5": 45, "M15": 60, "M30": 120, "H1": 180, "H4": 600, "D1": 900}
_CACHE: dict[tuple[str, str, int], tuple[float, list[dict], str]] = {}


def normalize_symbol(symbol: str | None) -> str:
    """'eur/usd', 'Gold', 'BTC' -> 'EURUSD', 'XAUUSD', 'BTCUSD'."""
    s = "".join(ch for ch in (symbol or "").upper() if ch.isalnum())
    return _ALIASES.get(s, s)


def _check(symbol: str, timeframe: str | None = None) -> tuple[str, str | None, dict | None]:
    sym = normalize_symbol(symbol)
    if not instruments.get_instrument(sym):
        return sym, None, {"error": f"Unknown symbol '{symbol}'.",
                           "hint": "Use a symbol such as EURUSD, XAUUSD, US30 or BTCUSD."}
    if timeframe is None:
        return sym, None, None
    tf = (timeframe or "").upper()
    if tf not in TIMEFRAMES:
        return sym, None, {"error": f"Invalid timeframe '{timeframe}'.",
                           "valid_timeframes": list(TIMEFRAMES)}
    return sym, tf, None


def clear_cache() -> None:
    _CACHE.clear()


async def fetch_candles(symbol: str, timeframe: str, count: int = 200) -> tuple[list[dict], str]:
    """Real vendor candles when configured and available, else synthetic.
    Returns (candles, source) where source is 'twelvedata', 'alphavantage',
    'binance' (crypto, no key needed) or 'synthetic'."""
    sym, tf = normalize_symbol(symbol), timeframe.upper()
    key = (sym, tf, count)
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < _TTL.get(tf, 120):
        return hit[1], hit[2]

    candles, source = None, "synthetic"
    if settings.MARKET_DATA_PROVIDER != "synthetic":
        for name, fetch in (("twelvedata", data_providers.twelvedata_candles),
                            ("alphavantage", data_providers.alphavantage_candles),
                            ("binance", data_providers.binance_candles)):
            try:
                got = await fetch(sym, tf, count)
            except Exception:           # a vendor outage must never break analysis
                got = None
            if got and len(got) >= 60:
                candles, source = got, name
                break
    if not candles:
        candles = market_service.get_candles(sym, tf, count)
    _CACHE[key] = (time.time(), candles, source)
    return candles, source


def _source_note(source: str) -> str:
    return ("Computed from real market candles." if source != "synthetic" else
            "Computed from VoltexAI's simulated feed (no market-data key configured "
            "or the vendor was unavailable). Treat levels as illustrative, not tradable.")


# ----------------------------- analysis -----------------------------

async def technical_signal(symbol: str, timeframe: str = "H1") -> dict:
    sym, tf, err = _check(symbol, timeframe)
    if err:
        return err
    candles, src = await fetch_candles(sym, tf, 200)
    sig = signal_engine.generate(sym, tf, candles=candles)
    sig["data_source"], sig["data_note"] = src, _source_note(src)
    return sig


async def top_down(symbol: str, mode: str = "day") -> dict:
    sym, _, err = _check(symbol)
    if err:
        return err
    cfg = topdown.MODES.get(mode, topdown.MODES["day"])
    htf_c, htf_src = await fetch_candles(sym, cfg["htf"], 200)
    ltf_c, ltf_src = await fetch_candles(sym, cfg["ltf"], 200)
    out = topdown.analyze(sym, mode if mode in topdown.MODES else "day",
                          htf_candles=htf_c, ltf_candles=ltf_c)
    src = htf_src if htf_src == ltf_src else f"{htf_src}+{ltf_src}"
    out["data_source"], out["data_note"] = src, _source_note(
        "synthetic" if "synthetic" in src else src)
    return out


async def liquidity_read(symbol: str, timeframe: str = "M15",
                         direction: str | None = None) -> dict:
    sym, tf, err = _check(symbol, timeframe)
    if err:
        return err
    d = (direction or "").upper() or None
    if d not in (None, "LONG", "SHORT"):
        return {"error": "direction must be LONG or SHORT (or omitted)."}
    candles, src = await fetch_candles(sym, tf, 300)
    out = liquidity.assess(sym, tf, d, candles=candles)
    out["pools"] = out.get("pools", [])[:6]
    out["data_source"], out["data_note"] = src, _source_note(src)
    return out


async def chart_pattern(symbol: str, timeframe: str = "H1",
                        include_candles: bool = False) -> dict:
    sym, tf, err = _check(symbol, timeframe)
    if err:
        return err
    candles, src = await fetch_candles(sym, tf, 120)
    if len(candles) < 40:
        return {"symbol": sym, "timeframe": tf, "error": "Not enough candle data."}
    res = chart_patterns.detect(candles, dp=market_service._dp(sym))
    if not include_candles:
        res.pop("candles", None)
    return {"symbol": sym, "timeframe": tf, **res,
            "data_source": src, "data_note": _source_note(src)}


async def pattern_confluence(symbol: str) -> dict:
    sym, _, err = _check(symbol)
    if err:
        return err
    per, sources = [], set()
    for tf in ("M15", "H1", "H4", "D1"):
        candles, src = await fetch_candles(sym, tf, 120)
        sources.add(src)
        if len(candles) >= 40:
            d = chart_patterns.detect(candles, dp=market_service._dp(sym))
            per.append({"tf": tf, "pattern": d["pattern"]["name"],
                        "direction": d["plan"]["direction"],
                        "confidence": d["pattern"]["confidence"],
                        "type": d["pattern"]["type"]})
    src = "+".join(sorted(sources))
    return {"symbol": sym, **chart_patterns.confluence(per), "data_source": src,
            "data_note": _source_note("synthetic" if "synthetic" in src else src)}


_GRADE_RANK = {"C": 0, "B": 1, "A": 2, "A+": 3}


async def scan_setups(timeframe: str = "H1", symbols: list[str] | None = None,
                      min_grade: str = "B") -> dict:
    """Score a small watchlist and return the actionable setups, best first."""
    tf = (timeframe or "H1").upper()
    if tf not in TIMEFRAMES:
        return {"error": f"Invalid timeframe '{timeframe}'.",
                "valid_timeframes": list(TIMEFRAMES)}
    want = _GRADE_RANK.get((min_grade or "B").upper(), 1)
    universe, unknown = [], []
    for s in (symbols or DEFAULT_WATCHLIST)[:SCAN_LIMIT]:
        n = normalize_symbol(s)
        (universe if instruments.get_instrument(n) else unknown).append(n)
    setups, sources = [], set()
    for sym in universe:
        candles, src = await fetch_candles(sym, tf, 200)
        sources.add(src)
        sig = signal_engine.generate(sym, tf, candles=candles)
        if sig.get("direction") in ("LONG", "SHORT") and \
                _GRADE_RANK.get(sig.get("grade", "C"), 0) >= want:
            setups.append({k: sig.get(k) for k in (
                "symbol", "direction", "grade", "confidence", "entry", "stop_loss",
                "tp1", "tp2", "risk_reward_tp1", "confluence_factors", "news_warning")}
                | {"data_source": src})
    setups.sort(key=lambda x: (_GRADE_RANK.get(x["grade"] or "C", 0), x["confidence"] or 0),
                reverse=True)
    out = {"timeframe": tf, "scanned": universe, "min_grade": min_grade,
           "count": len(setups), "setups": setups,
           "data_source": "+".join(sorted(sources)) or "none"}
    if unknown:
        out["unknown"] = unknown
    return out


async def price_history(symbol: str, timeframe: str = "H1", bars: int = 48) -> dict:
    """Compact recent OHLC plus summary statistics."""
    sym, tf, err = _check(symbol, timeframe)
    if err:
        return err
    try:
        n = max(10, min(int(bars), 120))
    except (TypeError, ValueError):
        n = 48
    candles, src = await fetch_candles(sym, tf, max(n, 60))
    tail = candles[-n:]
    dp = market_service._dp(sym)
    first, last = tail[0]["open"], tail[-1]["close"]
    trs = [max(c["high"] - c["low"], abs(c["high"] - p["close"]), abs(c["low"] - p["close"]))
           for p, c in zip(tail, tail[1:])]
    return {
        "symbol": sym, "timeframe": tf, "bars": len(tail), "data_source": src,
        "open": round(first, dp), "close": round(last, dp),
        "high": round(max(c["high"] for c in tail), dp),
        "low": round(min(c["low"] for c in tail), dp),
        "change_pct": round((last - first) / first * 100, 3) if first else 0.0,
        "atr": round(sum(trs[-14:]) / max(1, len(trs[-14:])), dp) if trs else 0.0,
        "candles": [[c["time"], round(c["open"], dp), round(c["high"], dp),
                     round(c["low"], dp), round(c["close"], dp)] for c in tail],
        "candle_format": "[unix_time, open, high, low, close]",
    }


async def market_snapshot(symbols: list[str]) -> dict:
    syms, unknown = [], []
    for s in (symbols or [])[:10]:
        n = normalize_symbol(s)
        (syms if instruments.get_instrument(n) else unknown).append(n)
    if not syms:
        return {"error": "Provide at least one known symbol.", "unknown": unknown}
    quotes = await market_service.get_quotes(syms)
    out = {"quotes": [{k: q.get(k) for k in ("symbol", "price", "bid", "ask", "change_pct",
                                              "day_high", "day_low", "spread", "source")}
                      for q in quotes]}
    if unknown:
        out["unknown"] = unknown
    return out


def market_sentiment() -> dict:
    ov = sentiment_service.overview()
    return ov if isinstance(ov, dict) else {"overview": ov}


def upcoming_news(days: int = 2) -> dict:
    try:
        d = max(1, min(int(days), 7))
    except (TypeError, ValueError):
        d = 2
    rows = news_events.calendar(d)
    keep = ("event", "currency", "impact", "time_cat", "countdown", "when_utc", "live")
    return {"days": d, "events": [{k: r.get(k) for k in keep if k in r} for r in rows[:15]]}


# ----------------------------- risk maths -----------------------------

async def _quote_to_usd(symbol: str) -> tuple[float, str]:
    """USD value of 1 unit of the instrument's quote currency.
    Non-forex instruments are treated as USD-quoted."""
    inst = instruments.get_instrument(symbol) or {}
    if inst.get("asset_class") != "forex" or symbol.endswith("USD"):
        return 1.0, "USD"
    quote = symbol[3:]
    direct = await market_service.get_price(f"{quote}USD")
    if direct:
        return float(direct), quote
    inverse = await market_service.get_price(f"USD{quote}")
    if inverse:
        return 1.0 / float(inverse), quote
    return 1.0, quote + " (no conversion rate; treated as USD)"


async def position_size(symbol: str, entry: float, stop_loss: float,
                        risk_amount: float, paper_accounting: bool = False) -> dict:
    """Units to trade so that hitting the stop loses `risk_amount` USD.

    paper_accounting=True sizes for VoltexAI's built-in paper broker, which books
    P&L as units x price change with no currency conversion."""
    sym, _, err = _check(symbol)
    if err:
        return err
    try:
        entry, stop_loss, risk_amount = float(entry), float(stop_loss), float(risk_amount)
    except (TypeError, ValueError):
        return {"error": "entry, stop_loss and risk_amount must be numbers."}
    dist = abs(entry - stop_loss)
    if dist <= 0 or risk_amount <= 0:
        return {"error": "Stop loss must differ from entry and risk must be positive."}
    if paper_accounting:
        usd_per_quote, quote = 1.0, "account currency (paper broker accounting)"
    else:
        usd_per_quote, quote = await _quote_to_usd(sym)
    loss_per_unit = dist * usd_per_quote
    units = risk_amount / loss_per_unit
    inst = instruments.get_instrument(sym)
    if inst["asset_class"] == "forex":
        units = float(int(units + 1e-6))          # whole units for FX; never round up
    else:
        units = round(units, 4)
    pip = inst["pip_size"]
    return {"symbol": sym, "units": units, "risk_amount_usd": round(units * loss_per_unit, 2),
            "stop_distance": round(dist, market_service._dp(sym)),
            "stop_distance_pips": round(dist / pip, 1),
            "quote_currency": quote, "usd_per_quote_unit": round(usd_per_quote, 6)}
