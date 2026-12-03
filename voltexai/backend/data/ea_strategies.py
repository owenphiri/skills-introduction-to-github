"""
The Voltex EA Fleet as executable strategies.

Every EA in data/eas.py has a spec here in the strategy-engine language, so the
same rules can be backtested, walk-forward optimised and deployed to the live
fleet. `knobs` are the parameters the optimiser is allowed to tune; a knob with
"paths" sets the same value in several places (e.g. long and short thresholds).
"""
from __future__ import annotations

import copy


def _c(left, op, right) -> dict:
    return {"left": left, "op": op, "right": right}


def ind(name: str, **p) -> dict:
    return {"ind": name, **p}


def val(v: float) -> dict:
    return {"value": v}


CLOSE, LOW, HIGH = ind("close"), ind("low"), ind("high")

PRESETS: dict[str, dict] = {
    "rl-alpha": {
        "symbol": "EURUSD", "timeframe": "H1",
        "engine": "Six-factor VoltexAI confluence score (trend, EMA stack, RSI zone, "
                  "MACD, volatility) with a MACD trigger; thresholds and exits are "
                  "re-tuned by walk-forward optimisation.",
        "spec": {
            "name": "RL Alpha — confluence core", "direction": "both",
            "entry": {
                "long": [[_c(ind("confluence_long"), ">", val(4.5)),
                          _c(ind("macd_hist"), "crosses_above", val(0))]],
                "short": [[_c(ind("confluence_short"), ">", val(4.5)),
                           _c(ind("macd_hist"), "crosses_below", val(0))]],
            },
            "filters": {"sessions": ["london", "newyork"]},
            "exit": {"stop_atr": 1.5, "take_profit_r": 2.5, "max_bars": 96},
            "risk": {"risk_pct": 1.0},
        },
        "knobs": [
            {"paths": ["entry.long.0.0.right.value", "entry.short.0.0.right.value"],
             "values": [3.5, 4.5, 5.5]},
            {"path": "exit.stop_atr", "values": [1.0, 1.5, 2.0]},
            {"path": "exit.take_profit_r", "values": [1.5, 2.5, 3.5]},
        ],
    },
    "gold-hydra": {
        "symbol": "XAUUSD", "timeframe": "M15",
        "engine": "Three heads on gold — 20-bar breakout with trend, Bollinger/RSI "
                  "mean reversion, and liquidity-sweep reversal — sharing one stop, "
                  "target and session filter.",
        "spec": {
            "name": "Gold Hydra — 3-head ensemble", "direction": "both",
            "entry": {
                "long": [
                    [_c(CLOSE, "crosses_above", ind("donchian_high", period=20)),
                     _c(CLOSE, ">", ind("ema", period=50))],
                    [_c(CLOSE, "<", ind("bb_lower", period=20, mult=2.0)),
                     _c(ind("rsi", period=14), "<", val(28))],
                    [_c(LOW, "<", ind("donchian_low", period=20)),
                     _c(CLOSE, ">", ind("donchian_low", period=20)),
                     _c(CLOSE, ">", ind("ema", period=200))],
                ],
                "short": [
                    [_c(CLOSE, "crosses_below", ind("donchian_low", period=20)),
                     _c(CLOSE, "<", ind("ema", period=50))],
                    [_c(CLOSE, ">", ind("bb_upper", period=20, mult=2.0)),
                     _c(ind("rsi", period=14), ">", val(72))],
                    [_c(HIGH, ">", ind("donchian_high", period=20)),
                     _c(CLOSE, "<", ind("donchian_high", period=20)),
                     _c(CLOSE, "<", ind("ema", period=200))],
                ],
            },
            "filters": {"sessions": ["london", "newyork"]},
            "exit": {"stop_atr": 1.2, "take_profit_r": 2.0, "max_bars": 48},
            "risk": {"risk_pct": 0.75},
        },
        "knobs": [{"path": "exit.stop_atr", "values": [1.0, 1.2, 1.6]},
                  {"path": "exit.take_profit_r", "values": [1.5, 2.0, 3.0]}],
    },
    "index-reaper": {
        "symbol": "NAS100", "timeframe": "M15",
        "engine": "New York killzone (12:00-15:00 UTC) breakout of the prior 2-hour "
                  "range, only in the direction of the 50 EMA; time-boxed exits.",
        "spec": {
            "name": "Index Reaper — NY killzone breakout", "direction": "both",
            "entry": {
                "long": [[_c(CLOSE, "crosses_above", ind("donchian_high", period=8)),
                          _c(CLOSE, ">", ind("ema", period=50))]],
                "short": [[_c(CLOSE, "crosses_below", ind("donchian_low", period=8)),
                           _c(CLOSE, "<", ind("ema", period=50))]],
            },
            "filters": {"sessions": ["newyork_killzone"]},
            "exit": {"stop_atr": 1.0, "take_profit_r": 2.0, "max_bars": 16},
            "risk": {"risk_pct": 1.0},
        },
        "knobs": [
            {"paths": ["entry.long.0.0.right.period", "entry.short.0.0.right.period"],
             "values": [6, 8, 12]},
            {"path": "exit.take_profit_r", "values": [1.5, 2.0, 3.0]},
        ],
    },
    "fx-sniper": {
        "symbol": "EURUSD", "timeframe": "H1",
        "engine": "Trend pullback: 50 EMA above/below the 200 EMA sets direction; enters "
                  "when RSI turns back out of the pullback zone. ATR stop, fixed R target.",
        "spec": {
            "name": "FX Sniper — trend pullback", "direction": "both",
            "entry": {
                "long": [[_c(ind("ema", period=50), ">", ind("ema", period=200)),
                          _c(ind("rsi", period=14), "crosses_above", val(40))]],
                "short": [[_c(ind("ema", period=50), "<", ind("ema", period=200)),
                           _c(ind("rsi", period=14), "crosses_below", val(60))]],
            },
            "exit": {"stop_atr": 1.5, "take_profit_r": 2.0, "max_bars": 72},
            "risk": {"risk_pct": 1.0},
        },
        "knobs": [{"path": "exit.stop_atr", "values": [1.0, 1.5, 2.0]},
                  {"path": "exit.take_profit_r", "values": [1.5, 2.0, 3.0]}],
    },
    "session-surge": {
        "symbol": "GBPUSD", "timeframe": "M15",
        "engine": "London and New York open breakouts of the prior 4-hour range, only "
                  "when volatility is present; short time stop.",
        "spec": {
            "name": "Session Surge — open breakout", "direction": "both",
            "entry": {
                "long": [[_c(CLOSE, "crosses_above", ind("donchian_high", period=16))]],
                "short": [[_c(CLOSE, "crosses_below", ind("donchian_low", period=16))]],
            },
            "filters": {"sessions": ["london_killzone", "newyork_killzone"],
                        "min_atr_pct": 0.03},
            "exit": {"stop_atr": 1.0, "take_profit_r": 1.5, "max_bars": 12},
            "risk": {"risk_pct": 0.75},
        },
        "knobs": [
            {"paths": ["entry.long.0.0.right.period", "entry.short.0.0.right.period"],
             "values": [12, 16, 24]},
            {"path": "exit.take_profit_r", "values": [1.2, 1.5, 2.0]},
        ],
    },
    "grid-guardian": {
        "symbol": "EURUSD", "timeframe": "H1",
        "engine": "Capped mean-reversion grid: buys below the lower Bollinger band, adds "
                  "at most 2 more entries 1 ATR apart, takes profit from the average "
                  "price, and a hard basket stop caps the total loss at the risk budget.",
        "spec": {
            "name": "Grid Guardian — capped grid", "direction": "both",
            "entry": {
                "long": [[_c(CLOSE, "<", ind("bb_lower", period=20, mult=2.0)),
                          _c(ind("rsi", period=14), "<", val(35))]],
                "short": [[_c(CLOSE, ">", ind("bb_upper", period=20, mult=2.0)),
                           _c(ind("rsi", period=14), ">", val(65))]],
            },
            "exit": {"stop_atr": 4.0, "take_profit_r": 0.5, "max_bars": 120},
            "risk": {"risk_pct": 1.0, "max_entries": 3, "spacing_atr": 1.0},
        },
        "knobs": [{"path": "risk.spacing_atr", "values": [0.75, 1.0, 1.5]},
                  {"path": "exit.take_profit_r", "values": [0.35, 0.5, 0.75]}],
    },
    "crypto-nomad": {
        "symbol": "BTCUSD", "timeframe": "H4",
        "engine": "20/50 EMA crossover in the direction of the 200 EMA with an ATR "
                  "trailing stop that lets trends run; sizing scales with volatility.",
        "spec": {
            "name": "Crypto Nomad — trend rider", "direction": "both",
            "entry": {
                "long": [[_c(ind("ema", period=20), "crosses_above", ind("ema", period=50)),
                          _c(CLOSE, ">", ind("ema", period=200))]],
                "short": [[_c(ind("ema", period=20), "crosses_below", ind("ema", period=50)),
                           _c(CLOSE, "<", ind("ema", period=200))]],
            },
            "exit": {"stop_atr": 2.0, "take_profit_r": 6.0, "trail_atr": 2.5},
            "risk": {"risk_pct": 1.0},
        },
        "knobs": [{"path": "exit.trail_atr", "values": [2.0, 2.5, 3.0]},
                  {"path": "exit.stop_atr", "values": [1.5, 2.0, 2.5]}],
    },
    "futures-phantom": {
        "symbol": "NQ", "timeframe": "M15",
        "engine": "Momentum breakouts on index futures confirmed by the confluence "
                  "score, New York session only, trailing stop; walk-forward tuned.",
        "spec": {
            "name": "Futures Phantom — momentum", "direction": "both",
            "entry": {
                "long": [[_c(ind("confluence_long"), ">", val(4.5)),
                          _c(CLOSE, "crosses_above", ind("donchian_high", period=20))]],
                "short": [[_c(ind("confluence_short"), ">", val(4.5)),
                           _c(CLOSE, "crosses_below", ind("donchian_low", period=20))]],
            },
            "filters": {"sessions": ["newyork"]},
            "exit": {"stop_atr": 1.2, "take_profit_r": 2.0, "trail_atr": 1.5, "max_bars": 24},
            "risk": {"risk_pct": 1.0},
        },
        "knobs": [{"path": "exit.stop_atr", "values": [1.0, 1.2, 1.6]},
                  {"path": "exit.trail_atr", "values": [1.0, 1.5, 2.0]}],
    },
}


def preset(ea_id: str) -> dict | None:
    p = PRESETS.get(ea_id)
    return copy.deepcopy(p) if p else None
