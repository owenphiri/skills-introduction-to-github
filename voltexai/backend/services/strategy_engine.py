"""
VoltexAI strategy engine — one rulebook for backtests and the live EA fleet.

A strategy is a JSON spec:

    {
      "name": "EMA trend pullback",
      "direction": "both",                       # long | short | both
      "entry": {                                  # OR of AND-sets per side
        "long":  [[cond, cond, ...], [cond, ...]],
        "short": [[cond, ...]]
      },
      "filters": {"sessions": ["london", "newyork"], "min_atr_pct": 0.0},
      "exit": {"stop_atr": 1.5, "take_profit_r": 2.0,
               "trail_atr": null, "max_bars": 48},
      "risk": {"risk_pct": 1.0, "max_entries": 1, "spacing_atr": 1.0}
    }

    cond    = {"left": operand, "op": ">"|"<"|"crosses_above"|"crosses_below",
               "right": operand}
    operand = {"ind": "ema", "period": 50} | {"ind": "close"} | {"value": 30} ...

Signals are evaluated on a CLOSED bar and filled at the NEXT bar's open, so a
backtest never sees the future. The live fleet calls the same `signal_at` and
`initial_levels`, so a deployed EA trades exactly the rules that were tested.

Backtests are hypothetical: they model spread, slippage and commission, but not
every real-world fill. Results computed on the simulated feed are labelled.
"""
from __future__ import annotations

import copy
import itertools
import math
from datetime import datetime, timezone
from statistics import mean, pstdev

from ..data import instruments

# ----------------------------- vocabulary -----------------------------

OPS = (">", "<", "crosses_above", "crosses_below")
DIRECTIONS = ("long", "short", "both")
SESSIONS = {                       # UTC hours [start, end)
    "asia": (0, 8), "london": (7, 16), "newyork": (12, 21),
    "london_killzone": (7, 10), "newyork_killzone": (12, 15),
}

# operand -> parameters it takes (with defaults and bounds)
INDICATORS: dict[str, dict] = {
    "close": {}, "open": {}, "high": {}, "low": {},
    "ema": {"period": (20, 2, 400)},
    "sma": {"period": (20, 2, 400)},
    "rsi": {"period": (14, 2, 100)},
    "atr": {"period": (14, 2, 100)},
    "atr_pct": {"period": (14, 2, 100)},
    "macd_line": {}, "macd_signal": {}, "macd_hist": {},
    "bb_upper": {"period": (20, 5, 200), "mult": (2.0, 0.5, 5.0)},
    "bb_mid": {"period": (20, 5, 200)},
    "bb_lower": {"period": (20, 5, 200), "mult": (2.0, 0.5, 5.0)},
    "donchian_high": {"period": (20, 2, 400)},
    "donchian_low": {"period": (20, 2, 400)},
    "confluence_long": {}, "confluence_short": {},
}
INDICATOR_HELP = {
    "close": "Close price", "open": "Open price", "high": "High", "low": "Low",
    "ema": "Exponential moving average", "sma": "Simple moving average",
    "rsi": "Relative Strength Index (0-100)", "atr": "Average True Range",
    "atr_pct": "ATR as % of price", "macd_line": "MACD line (12/26)",
    "macd_signal": "MACD signal (9)", "macd_hist": "MACD histogram",
    "bb_upper": "Bollinger upper band", "bb_mid": "Bollinger middle band",
    "bb_lower": "Bollinger lower band",
    "donchian_high": "Highest high of the previous N bars (breakout level)",
    "donchian_low": "Lowest low of the previous N bars (breakdown level)",
    "confluence_long": "VoltexAI bullish confluence score (0-6)",
    "confluence_short": "VoltexAI bearish confluence score (0-6)",
}

LIMITS = {"conditions": 8, "sets": 4, "bars_min": 150, "bars_max": 3000}
EXIT_BOUNDS = {"stop_atr": (0.2, 10.0), "take_profit_r": (0.2, 20.0),
               "trail_atr": (0.2, 10.0), "max_bars": (1, 1000)}
RISK_BOUNDS = {"risk_pct": (0.1, 5.0), "max_entries": (1, 5), "spacing_atr": (0.2, 5.0)}

# default trading costs in pips (or % of price for crypto/stocks)
_SPREAD_PIPS = {"forex": 1.2, "metals": 25, "energy": 3, "indices": 4,
                "futures": 1, "synthetics": 0}
_SPREAD_PCT = {"crypto": 0.05, "stocks": 0.02}
START_EQUITY = 10_000.0


class SpecError(ValueError):
    """The strategy spec is invalid; the message says why."""


# ----------------------------- validation -----------------------------

def _num(v, lo, hi, what) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise SpecError(f"{what} must be a number")
    if not lo <= v <= hi:
        raise SpecError(f"{what} must be between {lo} and {hi}")
    return float(v)


def _operand(o, where: str) -> dict:
    if not isinstance(o, dict):
        raise SpecError(f"{where} must be an object")
    if "value" in o:
        return {"value": _num(o["value"], -1e12, 1e12, f"{where}.value")}
    name = o.get("ind")
    if name not in INDICATORS:
        raise SpecError(f"{where}: unknown indicator '{name}'")
    out = {"ind": name}
    for p, (default, lo, hi) in INDICATORS[name].items():
        v = o.get(p, default)
        v = _num(v, lo, hi, f"{where}.{p}")
        out[p] = int(v) if p == "period" else v
    extra = set(o) - {"ind"} - set(INDICATORS[name])
    if extra:
        raise SpecError(f"{where}: unexpected field(s) {sorted(extra)}")
    return out


def _sets(raw, side: str) -> list[list[dict]]:
    if raw in (None, []):
        return []
    if not isinstance(raw, list):
        raise SpecError(f"entry.{side} must be a list")
    sets = [raw] if raw and isinstance(raw[0], dict) else raw
    if len(sets) > LIMITS["sets"]:
        raise SpecError(f"entry.{side} allows at most {LIMITS['sets']} rule sets")
    out = []
    for si, s in enumerate(sets):
        if not isinstance(s, list) or not s:
            raise SpecError(f"entry.{side}[{si}] must be a non-empty list of conditions")
        if len(s) > LIMITS["conditions"]:
            raise SpecError(f"entry.{side}[{si}] allows at most {LIMITS['conditions']} conditions")
        conds = []
        for ci, c in enumerate(s):
            w = f"entry.{side}[{si}][{ci}]"
            if not isinstance(c, dict) or c.get("op") not in OPS:
                raise SpecError(f"{w}.op must be one of {list(OPS)}")
            conds.append({"left": _operand(c.get("left"), f"{w}.left"), "op": c["op"],
                          "right": _operand(c.get("right"), f"{w}.right")})
        out.append(conds)
    return out


def validate_spec(spec: dict) -> dict:
    """Return a normalised copy of `spec` or raise SpecError."""
    if not isinstance(spec, dict):
        raise SpecError("strategy must be an object")
    direction = spec.get("direction", "both")
    if direction not in DIRECTIONS:
        raise SpecError(f"direction must be one of {list(DIRECTIONS)}")
    entry = spec.get("entry") or {}
    longs = _sets(entry.get("long"), "long") if direction in ("long", "both") else []
    shorts = _sets(entry.get("short"), "short") if direction in ("short", "both") else []
    if not longs and not shorts:
        raise SpecError("add at least one entry condition")

    f = spec.get("filters") or {}
    sessions = f.get("sessions") or []
    if not isinstance(sessions, list) or any(s not in SESSIONS for s in sessions):
        raise SpecError(f"filters.sessions must be a list drawn from {list(SESSIONS)}")
    min_atr = _num(f.get("min_atr_pct", 0.0), 0.0, 50.0, "filters.min_atr_pct")

    x = spec.get("exit") or {}
    exit_ = {"stop_atr": _num(x.get("stop_atr", 1.5), *EXIT_BOUNDS["stop_atr"], "exit.stop_atr"),
             "take_profit_r": _num(x.get("take_profit_r", 2.0), *EXIT_BOUNDS["take_profit_r"],
                                   "exit.take_profit_r"),
             "trail_atr": None, "max_bars": None}
    if x.get("trail_atr") not in (None, 0):
        exit_["trail_atr"] = _num(x["trail_atr"], *EXIT_BOUNDS["trail_atr"], "exit.trail_atr")
    if x.get("max_bars") not in (None, 0):
        exit_["max_bars"] = int(_num(x["max_bars"], *EXIT_BOUNDS["max_bars"], "exit.max_bars"))

    r = spec.get("risk") or {}
    risk = {"risk_pct": _num(r.get("risk_pct", 1.0), *RISK_BOUNDS["risk_pct"], "risk.risk_pct"),
            "max_entries": int(_num(r.get("max_entries", 1), *RISK_BOUNDS["max_entries"],
                                    "risk.max_entries")),
            "spacing_atr": _num(r.get("spacing_atr", 1.0), *RISK_BOUNDS["spacing_atr"],
                                "risk.spacing_atr")}
    name = str(spec.get("name") or "Custom strategy")[:80]
    return {"name": name, "direction": direction, "entry": {"long": longs, "short": shorts},
            "filters": {"sessions": sessions, "min_atr_pct": min_atr},
            "exit": exit_, "risk": risk}


# ----------------------------- indicators -----------------------------

def _ema(vals: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    if len(vals) < n:
        return out
    k = 2 / (n + 1)
    e = sum(vals[:n]) / n
    out[n - 1] = e
    for i in range(n, len(vals)):
        e = vals[i] * k + e * (1 - k)
        out[i] = e
    return out


def _sma(vals: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    s = 0.0
    for i, v in enumerate(vals):
        s += v
        if i >= n:
            s -= vals[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def _wilder(vals: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    if len(vals) < n:
        return out
    a = sum(vals[:n]) / n
    out[n - 1] = a
    for i in range(n, len(vals)):
        a = (a * (n - 1) + vals[i]) / n
        out[i] = a
    return out


class Indicators:
    """Lazily computed indicator series over one candle list (memoised)."""

    def __init__(self, candles: list[dict]):
        self.c = candles
        self.n = len(candles)
        self.close = [x["close"] for x in candles]
        self.open = [x["open"] for x in candles]
        self.high = [x["high"] for x in candles]
        self.low = [x["low"] for x in candles]
        self.hours = [datetime.fromtimestamp(int(x["time"]), tz=timezone.utc).hour
                      for x in candles]
        self._memo: dict[tuple, list] = {}

    def series(self, o: dict) -> list:
        if "value" in o:
            return [o["value"]] * self.n
        key = tuple(sorted(o.items()))
        if key not in self._memo:
            self._memo[key] = self._compute(o)
        return self._memo[key]

    def _compute(self, o: dict) -> list:
        name, p = o["ind"], o.get("period")
        if name in ("close", "open", "high", "low"):
            return getattr(self, name)
        if name == "ema":
            return _ema(self.close, p)
        if name == "sma":
            return _sma(self.close, p)
        if name == "rsi":
            gains, losses = [0.0], [0.0]
            for i in range(1, self.n):
                d = self.close[i] - self.close[i - 1]
                gains.append(max(d, 0.0))
                losses.append(max(-d, 0.0))
            ag, al = _wilder(gains, p), _wilder(losses, p)
            return [None if g is None else (100.0 if l == 0 else 100 - 100 / (1 + g / l))
                    for g, l in zip(ag, al)]
        if name in ("atr", "atr_pct"):
            tr = [self.high[0] - self.low[0]] + [
                max(self.high[i] - self.low[i], abs(self.high[i] - self.close[i - 1]),
                    abs(self.low[i] - self.close[i - 1])) for i in range(1, self.n)]
            a = _wilder(tr, p)
            if name == "atr":
                return a
            return [None if v is None else v / self.close[i] * 100 for i, v in enumerate(a)]
        if name in ("macd_line", "macd_signal", "macd_hist"):
            fast, slow = _ema(self.close, 12), _ema(self.close, 26)
            line = [None if f is None or s is None else f - s for f, s in zip(fast, slow)]
            first = next((i for i, v in enumerate(line) if v is not None), self.n)
            sig_tail = _ema([v for v in line[first:]], 9) if first < self.n else []
            sig = [None] * first + sig_tail
            if name == "macd_line":
                return line
            if name == "macd_signal":
                return sig
            return [None if a is None or b is None else a - b for a, b in zip(line, sig)]
        if name in ("bb_upper", "bb_mid", "bb_lower"):
            mid = _sma(self.close, p)
            if name == "bb_mid":
                return mid
            mult = o.get("mult", 2.0)
            out = [None] * self.n
            for i in range(p - 1, self.n):
                w = self.close[i - p + 1:i + 1]
                sd = pstdev(w)
                out[i] = mid[i] + mult * sd if name == "bb_upper" else mid[i] - mult * sd
            return out
        if name in ("donchian_high", "donchian_low"):
            src = self.high if name == "donchian_high" else self.low
            fn = max if name == "donchian_high" else min
            return [None if i < p else fn(src[i - p:i]) for i in range(self.n)]
        if name in ("confluence_long", "confluence_short"):
            return self._confluence(name == "confluence_long")
        raise SpecError(f"indicator '{name}' is not implemented")

    def _confluence(self, bull: bool) -> list:
        e20, e50, e200 = _ema(self.close, 20), _ema(self.close, 50), _ema(self.close, 200)
        rsi = self.series({"ind": "rsi", "period": 14})
        hist = self.series({"ind": "macd_hist"})
        atrp = self.series({"ind": "atr_pct", "period": 14})
        base = _sma([v if v is not None else 0.0 for v in atrp], 50)
        out = []
        for i in range(self.n):
            vals = (e20[i], e50[i], e200[i], rsi[i], hist[i], atrp[i], base[i])
            if any(v is None for v in vals):
                out.append(None)
                continue
            c = self.close[i]
            if bull:
                pts = [c > e50[i], e20[i] > e50[i], c > e200[i], 50 <= rsi[i] <= 72,
                       hist[i] > 0, atrp[i] >= base[i]]
            else:
                pts = [c < e50[i], e20[i] < e50[i], c < e200[i], 28 <= rsi[i] <= 50,
                       hist[i] < 0, atrp[i] >= base[i]]
            out.append(float(sum(pts)))
        return out

    def atr(self, i: int) -> float | None:
        return self.series({"ind": "atr", "period": 14})[i]


# ----------------------------- signals -----------------------------

def _cond(ind: Indicators, c: dict, i: int) -> bool:
    L, R = ind.series(c["left"]), ind.series(c["right"])
    a, b = L[i], R[i]
    if a is None or b is None:
        return False
    if c["op"] == ">":
        return a > b
    if c["op"] == "<":
        return a < b
    if i < 1 or L[i - 1] is None or R[i - 1] is None:
        return False
    if c["op"] == "crosses_above":
        return L[i - 1] <= R[i - 1] and a > b
    return L[i - 1] >= R[i - 1] and a < b                      # crosses_below


def _filters_ok(spec: dict, ind: Indicators, i: int) -> bool:
    f = spec["filters"]
    if f["sessions"]:
        h = ind.hours[i]
        if not any(lo <= h < hi for lo, hi in (SESSIONS[s] for s in f["sessions"])):
            return False
    if f["min_atr_pct"]:
        a = ind.series({"ind": "atr_pct", "period": 14})[i]
        if a is None or a < f["min_atr_pct"]:
            return False
    return True


def signal_at(spec: dict, ind: Indicators, i: int) -> str | None:
    """'long', 'short' or None for the CLOSED bar i (spec already validated)."""
    if ind.atr(i) is None or not _filters_ok(spec, ind, i):
        return None
    for side in ("long", "short"):
        if any(all(_cond(ind, c, i) for c in s) for s in spec["entry"][side]):
            return side
    return None


def initial_levels(spec: dict, side: str, entry: float, atr: float) -> tuple[float, float, float]:
    """(stop, take_profit, stop_distance) for a fresh position."""
    dist = spec["exit"]["stop_atr"] * atr
    tp_dist = spec["exit"]["take_profit_r"] * dist
    if side == "long":
        return entry - dist, entry + tp_dist, dist
    return entry + dist, entry - tp_dist, dist


# ----------------------------- costs -----------------------------

def default_costs(symbol: str, price: float) -> dict:
    inst = instruments.get_instrument(symbol) or {}
    ac = inst.get("asset_class", "forex")
    if ac in _SPREAD_PCT:
        spread = price * _SPREAD_PCT[ac] / 100
    else:
        spread = _SPREAD_PIPS.get(ac, 1.0) * inst.get("pip_size", 0.0001)
    return {"spread": spread, "slippage": spread * 0.25, "commission_bps": 0.0}


# ----------------------------- backtest -----------------------------

def _dd(curve: list[float]) -> float:
    peak, worst = curve[0] if curve else 0.0, 0.0
    for v in curve:
        peak = max(peak, v)
        if peak > 0:
            worst = max(worst, (peak - v) / peak)
    return worst * 100


def _metrics(trades: list[dict], curve: list[float], bars: int, in_market: int) -> dict:
    rs = [t["r"] for t in trades]
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r <= 0]
    gross_w = sum(t["pnl"] for t in trades if t["pnl"] > 0)
    gross_l = -sum(t["pnl"] for t in trades if t["pnl"] <= 0)
    streak = worst = 0
    for r in rs:
        streak = streak + 1 if r <= 0 else 0
        worst = max(worst, streak)
    sd = pstdev(rs) if len(rs) > 1 else 0.0
    end = curve[-1] if curve else START_EQUITY
    return {
        "trades": len(trades),
        "win_rate": round(len(wins) / len(rs) * 100, 1) if rs else 0.0,
        "profit_factor": round(gross_w / gross_l, 2) if gross_l > 0 else (
            None if not gross_w else 99.0),
        "expectancy_r": round(mean(rs), 3) if rs else 0.0,
        "avg_win_r": round(mean(wins), 2) if wins else 0.0,
        "avg_loss_r": round(mean(losses), 2) if losses else 0.0,
        "total_return_pct": round((end - START_EQUITY) / START_EQUITY * 100, 2),
        "max_drawdown_pct": round(_dd(curve), 2),
        "sharpe_per_trade": round(mean(rs) / sd * math.sqrt(len(rs)), 2) if sd > 0 else 0.0,
        "longest_losing_streak": worst,
        "exposure_pct": round(in_market / bars * 100, 1) if bars else 0.0,
        "final_equity": round(end, 2),
    }


def backtest(spec: dict, candles: list[dict], symbol: str, *,
             costs: dict | None = None, window: tuple[int, int] | None = None,
             ind: Indicators | None = None, keep_trades: int = 300) -> dict:
    """Simulate `spec` over `candles`. Entries can only start inside `window`
    (bar indexes); earlier bars only warm up the indicators."""
    n = len(candles)
    ind = ind or Indicators(candles)
    costs = costs or default_costs(symbol, candles[-1]["close"] if candles else 1.0)
    half, slip = costs["spread"] / 2, costs["slippage"]
    comm = costs.get("commission_bps", 0.0) / 10_000
    lo, hi = window or (0, n)
    lo = max(lo, 1)
    risk_pct = spec["risk"]["risk_pct"] / 100
    max_entries, spacing = spec["risk"]["max_entries"], spec["risk"]["spacing_atr"]
    x = spec["exit"]

    equity = START_EQUITY
    curve, times = [], []
    trades: list[dict] = []
    pos = None            # {"side","fills":[(price,units)],"stop","tp","risk","dist","i0","atr0"}
    pending = None        # {"side","atr","kind": "open"|"add"}
    in_market = 0

    def close_pos(price: float, i: int, reason: str):
        nonlocal equity, pos
        d = 1 if pos["side"] == "long" else -1
        units = sum(u for _, u in pos["fills"])
        pnl = sum((price - p) * u * d for p, u in pos["fills"])
        pnl -= comm * price * units
        equity += pnl
        avg = sum(p * u for p, u in pos["fills"]) / units
        trades.append({"side": pos["side"], "entry_time": candles[pos["i0"]]["time"],
                       "exit_time": candles[i]["time"], "entry": round(avg, 6),
                       "exit": round(price, 6), "entries": len(pos["fills"]),
                       "pnl": round(pnl, 2), "r": round(pnl / pos["risk"], 3) if pos["risk"] else 0.0,
                       "bars": i - pos["i0"], "reason": reason})
        pos = None

    for i in range(lo, min(hi, n)):
        bar = candles[i]
        # 1) fill an order queued at the previous close, at this bar's open
        if pending:
            side, a = pending["side"], pending["atr"]
            d = 1 if side == "long" else -1
            fill = bar["open"] + d * (half + slip)
            if pending["kind"] == "open":
                stop, tp, dist = initial_levels(spec, side, fill, a)
                risk_amt = equity * risk_pct
                units = (risk_amt / max_entries) / dist if dist > 0 else 0.0
                if units > 0:
                    equity -= comm * fill * units
                    pos = {"side": side, "fills": [(fill, units)], "stop": stop, "tp": tp,
                           "risk": risk_amt, "dist": dist, "i0": i, "atr0": a}
            elif pos:
                units = pos["fills"][0][1]
                equity -= comm * fill * units
                pos["fills"].append((fill, units))
                avg = sum(p * u for p, u in pos["fills"]) / sum(u for _, u in pos["fills"])
                pos["tp"] = avg + d * x["take_profit_r"] * pos["dist"]
            pending = None

        # 2) exits inside this bar (stop checked first: conservative)
        if pos:
            in_market += 1
            long_ = pos["side"] == "long"
            if (bar["low"] <= pos["stop"]) if long_ else (bar["high"] >= pos["stop"]):
                px = min(pos["stop"], bar["open"]) if long_ else max(pos["stop"], bar["open"])
                close_pos(px - half - slip if long_ else px + half + slip, i, "stop")
            elif (bar["high"] >= pos["tp"]) if long_ else (bar["low"] <= pos["tp"]):
                close_pos(pos["tp"] - half if long_ else pos["tp"] + half, i, "target")
            elif x["max_bars"] and i - pos["i0"] >= x["max_bars"]:
                close_pos(bar["close"] - half - slip if long_ else bar["close"] + half + slip,
                          i, "time")
            else:
                a = ind.atr(i)
                if x["trail_atr"] and a:
                    if long_:
                        pos["stop"] = max(pos["stop"], bar["close"] - x["trail_atr"] * a)
                    else:
                        pos["stop"] = min(pos["stop"], bar["close"] + x["trail_atr"] * a)
                if len(pos["fills"]) < max_entries and a and i + 1 < min(hi, n):
                    last = pos["fills"][-1][0]
                    adverse = (last - bar["close"]) if long_ else (bar["close"] - last)
                    if adverse >= spacing * a:
                        pending = {"side": pos["side"], "atr": a, "kind": "add"}

        # 3) new signal at this close, filled next bar
        if not pos and not pending and i + 1 < min(hi, n):
            side = signal_at(spec, ind, i)
            if side:
                pending = {"side": side, "atr": ind.atr(i), "kind": "open"}

        # mark-to-market equity
        mtm = equity
        if pos:
            d = 1 if pos["side"] == "long" else -1
            mtm += sum((bar["close"] - p) * u * d for p, u in pos["fills"])
        curve.append(mtm)
        times.append(bar["time"])

    if pos:                                        # close anything left at the end
        last_i = min(hi, n) - 1
        px = candles[last_i]["close"]
        close_pos(px - half if pos["side"] == "long" else px + half, last_i, "end of data")
        curve[-1] = equity

    bars = max(0, min(hi, n) - lo)
    step = max(1, len(curve) // 300)
    return {
        "metrics": _metrics(trades, curve or [START_EQUITY], bars, in_market),
        "equity_curve": [{"time": t, "equity": round(v, 2)}
                         for t, v in list(zip(times, curve))[::step]],
        "trades": trades[-keep_trades:],
        "bars_tested": bars,
        "from_time": candles[lo]["time"] if lo < n else None,
        "to_time": candles[min(hi, n) - 1]["time"] if n else None,
        "costs": {k: round(v, 6) for k, v in costs.items()},
    }


def walk_forward(spec: dict, candles: list[dict], symbol: str, split: float = 0.7,
                 warmup: int = 210, costs: dict | None = None) -> dict:
    """Full-period backtest plus an in-sample / out-of-sample split."""
    ind = Indicators(candles)
    n = len(candles)
    cut = max(warmup + 20, int(n * split))
    full = backtest(spec, candles, symbol, costs=costs, window=(warmup, n), ind=ind)
    ins = backtest(spec, candles, symbol, costs=costs, window=(warmup, cut), ind=ind, keep_trades=0)
    oos = backtest(spec, candles, symbol, costs=costs, window=(cut, n), ind=ind, keep_trades=0)
    return {**full, "in_sample": ins["metrics"], "out_of_sample": oos["metrics"],
            "split_time": candles[cut]["time"] if cut < n else None}


# ----------------------------- optimisation -----------------------------

def _set_path(spec: dict, path: str, value):
    node = spec
    keys = path.split(".")
    for k in keys[:-1]:
        node = node[int(k)] if isinstance(node, list) else node[k]
    last = keys[-1]
    if isinstance(node, list):
        node[int(last)] = value
    else:
        node[last] = value


def _knob_name(k: dict) -> str:
    return k.get("label") or k.get("path") or " + ".join(k.get("paths", []))


def optimize(spec: dict, candles: list[dict], symbol: str, knobs: list[dict],
             split: float = 0.7, warmup: int = 210, min_trades: int = 8,
             max_combos: int = 48) -> dict:
    """Walk-forward parameter search: pick the best combination on the
    in-sample period only, then report how it did on unseen out-of-sample data."""
    if not knobs:
        raise SpecError("nothing to optimise: give at least one knob")
    grids = [k["values"][:8] for k in knobs]
    combos = list(itertools.product(*grids))[:max_combos]
    ind = Indicators(candles)
    n = len(candles)
    cut = max(warmup + 20, int(n * split))
    tried = []
    for combo in combos:
        s = copy.deepcopy(spec)
        try:
            for k, v in zip(knobs, combo):
                for path in k.get("paths") or [k["path"]]:
                    _set_path(s, path, v)
            s = validate_spec(s)
        except (SpecError, KeyError, IndexError, ValueError, TypeError):
            continue
        m = backtest(s, candles, symbol, window=(warmup, cut), ind=ind, keep_trades=0)["metrics"]
        score = m["expectancy_r"] * math.sqrt(m["trades"]) if m["trades"] >= min_trades else -1e9
        tried.append({"params": {_knob_name(k): v for k, v in zip(knobs, combo)},
                      "in_sample": m, "score": round(score, 3), "_spec": s})
    if not tried:
        raise SpecError("no valid parameter combination")
    tried.sort(key=lambda t: t["score"], reverse=True)
    best = tried[0]
    oos = backtest(best["_spec"], candles, symbol, window=(cut, n), ind=ind, keep_trades=0)["metrics"]
    base = backtest(spec, candles, symbol, window=(cut, n), ind=ind, keep_trades=0)["metrics"]
    overfit = best["in_sample"]["expectancy_r"] > 0 and oos["expectancy_r"] <= 0
    return {
        "combinations_tested": len(tried),
        "best_params": best["params"], "best_spec": best["_spec"],
        "in_sample": best["in_sample"], "out_of_sample": oos,
        "baseline_out_of_sample": base,
        "overfit_warning": overfit,
        "verdict": ("Out-of-sample results fell apart — the in-sample winner is likely "
                    "curve-fitted. Keep the original settings." if overfit else
                    "The optimised settings held up on unseen data." if
                    oos["expectancy_r"] >= base["expectancy_r"] else
                    "The optimised settings did worse than the original on unseen data."),
        "leaderboard": [{k: t[k] for k in ("params", "score")} |
                        {"in_sample_trades": t["in_sample"]["trades"],
                         "in_sample_expectancy_r": t["in_sample"]["expectancy_r"]}
                        for t in tried[:8]],
        "split_time": candles[cut]["time"] if cut < n else None,
    }


def catalog() -> dict:
    """Vocabulary for the strategy builder UI."""
    return {
        "indicators": [{"ind": k, "label": INDICATOR_HELP.get(k, k),
                        "params": {p: {"default": d, "min": lo, "max": hi}
                                   for p, (d, lo, hi) in v.items()}}
                       for k, v in INDICATORS.items()],
        "ops": list(OPS), "directions": list(DIRECTIONS),
        "sessions": {k: f"{a:02d}:00-{b:02d}:00 UTC" for k, (a, b) in SESSIONS.items()},
        "exit_bounds": EXIT_BOUNDS, "risk_bounds": RISK_BOUNDS, "limits": LIMITS,
    }
