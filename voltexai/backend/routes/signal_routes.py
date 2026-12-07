"""
VoltexAI - Algorithmic signal routes (the live scanner)
GET /api/signals/{symbol}        - single algorithmic signal for a symbol/timeframe
GET /api/signals                 - scan a list/class and return ranked signals
GET /api/signals/board/top       - the headline board: best signals right now

These run the deterministic engine (no LLM, no AI quota) so they are public and
cheap, powering the live Signals dashboard and the mobile app. The Claude-narrated
signal stays at POST /api/ai/signal for paid users who want the full write-up.
"""
import logging

from fastapi import APIRouter, Query, HTTPException, Depends

from ..services import signal_engine, topdown
from ..services.claude_service import claude_service
from ..data.instruments import list_by_class, ALL_SYMBOLS
from ..models import User
from ..middleware.auth_middleware import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/signals", tags=["signals"])


@router.get("/board/top")
def top_board(timeframe: str = Query("M15"),
              min_confidence: int = Query(7, ge=0, le=10),  # A / A+ only by default
              limit: int = Query(12, ge=1, le=40)):
    signals = signal_engine.scan(ALL_SYMBOLS, timeframe, min_confidence)
    return {"timeframe": timeframe.upper(), "count": len(signals),
            "min_grade": signal_engine._grade(min_confidence),
            "signals": signals[:limit]}


@router.get("")
def scan(asset_class: str = Query("all"),
         symbols: str = Query(None, description="comma-separated symbols"),
         timeframe: str = Query("M15"),
         min_confidence: int = Query(5, ge=0, le=10)):
    if symbols:
        syms = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    else:
        syms = [i["symbol"] for i in list_by_class(asset_class)]
    signals = signal_engine.scan(syms, timeframe, min_confidence)
    return {"timeframe": timeframe.upper(), "asset_class": asset_class,
            "count": len(signals), "signals": signals}


@router.get("/quality")
def quality(asset_class: str = Query("all"),
            timeframe: str = Query("M15"),
            htf: str = Query("H1"),
            min_grade: str = Query("A", pattern="^(A\\+|A|B|C)$"),
            min_rr: float = Query(1.8, ge=0),
            session_gate: bool = Query(False),
            limit: int = Query(24, ge=1, le=100)):
    """Wide-scope quality scan: only high-grade, higher-timeframe-confirmed,
    execution-ready trades across CFDs, metals, futures, crypto & synthetics."""
    syms = [i["symbol"] for i in list_by_class(asset_class)]
    sigs = signal_engine.quality_scan(syms, timeframe, htf, min_grade, min_rr,
                                      session_gate, limit)
    return {"asset_class": asset_class, "timeframe": timeframe.upper(),
            "htf": htf.upper(), "min_grade": min_grade, "min_rr": min_rr,
            "scanned": len(syms), "count": len(sigs), "signals": sigs}


@router.get("/topdown/{symbol}")
async def topdown_analysis(symbol: str, mode: str = Query("day", pattern="^(day|intraday)$")):
    """Top-down multi-timeframe read: HTF bias → LTF entry, one clear verdict.
    Uses real vendor candles when a market-data key is set (see data_source)."""
    from ..services import live_analysis
    res = await live_analysis.top_down(symbol, mode)
    if res.get("error"):
        raise HTTPException(404, res["error"])
    return res


_DEEP_CACHE: dict = {}
_DEEP_TTL_S = 60


@router.get("/deep/{symbol}")
async def deep_analysis(symbol: str, mode: str = Query("day", pattern="^(day|intraday)$")):
    """VoltexAI Deep Analysis for the landing stage: the top-down verdict, its
    trade levels, and the liquidity map (range, equilibrium, pools, sweep), all
    computed from the same candles. Public, cached for a minute."""
    import time
    from ..services import live_analysis
    from ..services.data_providers import BINANCE_PAIRS
    key = (symbol.upper(), mode)
    hit = _DEEP_CACHE.get(key)
    if hit and time.time() - hit[0] < _DEEP_TTL_S:
        return hit[1]
    td = await live_analysis.top_down(symbol, mode)
    if td.get("error"):
        raise HTTPException(404, td["error"])
    entry_tf = (td.get("entry") or {}).get("timeframe") or "H1"
    liq = await live_analysis.liquidity_read(symbol, entry_tf)
    e = td.get("entry") or {}
    levels = []
    if td.get("aligned") and e.get("entry"):
        levels += [{"price": e["entry"], "kind": "entry", "label": "Entry"},
                   {"price": e.get("stop_loss"), "kind": "sl", "label": "Stop"}]
        levels += [{"price": e.get(f"tp{i}"), "kind": "tp", "label": f"TP{i}"} for i in (1, 2, 3)]
    rng = liq.get("range") or {}
    if rng.get("equilibrium"):
        levels.append({"price": rng["equilibrium"], "kind": "eq", "label": "Equilibrium"})
    draw = liq.get("draw_on_liquidity") or {}
    for side in ("buy_side", "sell_side"):
        p = draw.get(side)
        if p and p.get("price"):
            levels.append({"price": p["price"], "kind": "liquidity",
                           "label": f"{p.get('kind', '')} · {p.get('label', '')}".strip(" ·")})
    out = {
        "symbol": td["symbol"], "mode": mode, "label": td.get("label"),
        "verdict": td.get("verdict"), "aligned": td.get("aligned"),
        "grade": td.get("grade"), "confidence": td.get("combined_confidence"),
        "headline": td.get("headline"), "bias": td.get("bias"), "entry": e,
        "session": td.get("session_context"),
        "liquidity": {"price": liq.get("price"), "range": rng,
                      "likely_draw": draw.get("likely_draw"),
                      "sweep": (liq.get("sweep") or {}).get("note"),
                      "stance": liq.get("stance"),
                      "pools": (liq.get("pools") or [])[:4]},
        "levels": [lv for lv in levels if lv.get("price")],
        "data_source": td.get("data_source"),
        "data_note": td.get("data_note"),
        "crypto_live_without_key": td["symbol"] in BINANCE_PAIRS,
    }
    _DEEP_CACHE[key] = (time.time(), out)
    return out


@router.get("/{symbol}/rationale")
async def rationale(symbol: str, timeframe: str = Query("M15"),
                    _: User = Depends(get_current_user)):
    """AI-narrated 'why' for a signal. Uses Claude when ANTHROPIC_API_KEY is set,
    otherwise a deterministic rationale built from the signal itself."""
    sig = signal_engine.generate(symbol, timeframe)
    if sig.get("error"):
        raise HTTPException(404, sig["error"])
    ai_text = await claude_service.signal_rationale(sig)
    return {
        "symbol": sig["symbol"], "timeframe": sig["timeframe"],
        "direction": sig["direction"], "grade": sig.get("grade"),
        "quality": sig.get("quality"),
        "rationale": ai_text or signal_engine.fallback_rationale(sig),
        "ai": bool(ai_text),
    }


@router.get("/{symbol}")
async def one(symbol: str, timeframe: str = Query("M15")):
    """One instrument's signal on real candles when a feed is available (crypto
    always, via Binance), else the simulated feed; data_source says which."""
    from ..services import live_analysis
    sig = await live_analysis.technical_signal(symbol, timeframe)
    if sig.get("error"):
        raise HTTPException(404, sig["error"])
    return sig
