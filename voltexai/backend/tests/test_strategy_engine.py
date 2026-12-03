"""Strategy engine: validation, indicators, fills without lookahead, exits, optimiser."""
import math
import random

import pytest

from backend.data import ea_strategies
from backend.services import market_service, strategy_engine as E

NOCOST = {"spread": 0.0, "slippage": 0.0, "commission_bps": 0.0}


def flat(n=300, px=1.0, rng=0.001, t0=1_700_000_000):
    return [{"time": t0 + i * 3600, "open": px, "high": px + rng, "low": px - rng, "close": px}
            for i in range(n)]


def always_long(**exit_):
    """A rule that fires on every bar (close > 0)."""
    return E.validate_spec({"direction": "long",
                            "entry": {"long": [[{"left": {"ind": "close"}, "op": ">",
                                                 "right": {"value": 0}}]]},
                            "exit": {"stop_atr": 1.0, "take_profit_r": 2.0, **exit_}})


# ----------------------------- validation -----------------------------

@pytest.mark.parametrize("bad,frag", [
    ({"entry": {}}, "at least one entry"),
    ({"entry": {"long": [[{"left": {"ind": "nope"}, "op": ">", "right": {"value": 1}}]]}}, "unknown indicator"),
    ({"entry": {"long": [[{"left": {"ind": "close"}, "op": "=>", "right": {"value": 1}}]]}}, "op must be"),
    ({"entry": {"long": [[{"left": {"ind": "ema", "period": 1}, "op": ">", "right": {"value": 1}}]]}}, "between"),
    ({"direction": "sideways"}, "direction"),
    ({"entry": {"long": [[{"left": {"ind": "close"}, "op": ">", "right": {"value": 1}}]]},
      "exit": {"stop_atr": 50}}, "stop_atr"),
    ({"entry": {"long": [[{"left": {"ind": "close"}, "op": ">", "right": {"value": 1}}]]},
      "filters": {"sessions": ["mars"]}}, "sessions"),
])
def test_invalid_specs_are_rejected_with_reasons(bad, frag):
    with pytest.raises(E.SpecError) as e:
        E.validate_spec(bad)
    assert frag in str(e.value)


def test_every_fleet_preset_is_valid_and_backtests():
    for ea_id, p in ea_strategies.PRESETS.items():
        spec = E.validate_spec(p["spec"])
        candles = market_service.get_candles(p["symbol"], p["timeframe"], 600)
        r = E.walk_forward(spec, candles, p["symbol"])
        assert {"metrics", "in_sample", "out_of_sample", "equity_curve"} <= set(r), ea_id
        assert r["metrics"]["max_drawdown_pct"] >= 0


# ----------------------------- indicators -----------------------------

def test_indicator_basics():
    ind = E.Indicators(flat(60, px=2.0))
    assert ind.series({"ind": "ema", "period": 10})[-1] == pytest.approx(2.0)
    rising = [{"time": i, "open": i, "high": i + 0.5, "low": i - 0.5, "close": i + 0.1}
              for i in range(1, 60)]
    assert E.Indicators(rising).series({"ind": "rsi", "period": 14})[-1] == pytest.approx(100.0)
    dh = E.Indicators(rising).series({"ind": "donchian_high", "period": 5})
    assert dh[10] == rising[9]["high"]          # previous 5 bars only, never the current one
    assert dh[3] is None


# ----------------------------- simulation -----------------------------

def test_entry_fills_at_next_open_not_signal_close():
    c = flat(300)
    c[250]["close"] = 1.05                       # signal bar closes high...
    c[251]["open"] = 1.02                        # ...next bar opens lower
    spec = E.validate_spec({"direction": "long", "entry": {"long": [[
        {"left": {"ind": "close"}, "op": ">", "right": {"value": 1.04}}]]},
        "exit": {"stop_atr": 1.0, "take_profit_r": 2.0, "max_bars": 1}})
    r = E.backtest(spec, c, "EURUSD", costs=NOCOST, window=(30, 300))
    assert r["trades"][0]["entry"] == pytest.approx(1.02)


def test_stop_is_assumed_first_when_a_bar_hits_both():
    c = flat(300)
    spec = always_long()
    r0 = E.backtest(spec, c, "EURUSD", costs=NOCOST, window=(30, 300))
    first = r0["trades"][0]
    i_entry = next(i for i, b in enumerate(c) if b["time"] == first["entry_time"])
    c[i_entry]["high"], c[i_entry]["low"] = 2.0, 0.5    # huge bar: hits stop and target
    r = E.backtest(spec, c, "EURUSD", costs=NOCOST, window=(30, 300))
    assert r["trades"][0]["reason"] == "stop" and r["trades"][0]["r"] < 0


def test_target_time_and_trailing_exits():
    c = flat(300)
    for i in range(200, 300):                    # steady rally from bar 200
        px = 1.0 + (i - 199) * 0.002
        c[i].update(open=px - 0.002, close=px, high=px + 0.0005, low=px - 0.0025)
    tgt = E.backtest(always_long(), c, "EURUSD", costs=NOCOST, window=(190, 300))
    assert any(t["reason"] == "target" and t["r"] > 1.5 for t in tgt["trades"])
    timed = E.backtest(always_long(max_bars=2, take_profit_r=20), flat(300), "EURUSD",
                       costs=NOCOST, window=(30, 300))
    assert all(t["reason"] == "time" for t in timed["trades"][:-1])
    trail = E.backtest(always_long(trail_atr=1.0, take_profit_r=20), c, "EURUSD",
                       costs=NOCOST, window=(190, 300))
    assert trail["trades"][0]["r"] > 1.0          # trailing stop locked in gains


def test_costs_lower_results():
    spec = always_long(max_bars=3)
    c = market_service.get_candles("EURUSD", "H1", 500)
    free = E.backtest(spec, c, "EURUSD", costs=NOCOST)["metrics"]["total_return_pct"]
    paid = E.backtest(spec, c, "EURUSD")["metrics"]["total_return_pct"]
    assert paid < free


def test_scale_in_never_exceeds_max_entries_or_risk():
    c = flat(300)
    for i in range(240, 300):                    # grind lower after a long entry
        px = 1.0 - (i - 239) * 0.0004
        c[i].update(open=px + 0.0004, close=px, high=px + 0.0005, low=px - 0.0003)
    spec = E.validate_spec({"direction": "long", "entry": {"long": [[
        {"left": {"ind": "close"}, "op": ">", "right": {"value": 0}}]]},
        "exit": {"stop_atr": 6.0, "take_profit_r": 0.5},
        "risk": {"risk_pct": 1.0, "max_entries": 3, "spacing_atr": 0.5}})
    r = E.backtest(spec, c, "EURUSD", costs=NOCOST, window=(230, 300))
    assert max(t["entries"] for t in r["trades"]) <= 3
    assert min(t["r"] for t in r["trades"]) >= -1.01


def test_engine_tracks_market_direction():
    def walk(drift, seed):
        random.seed(seed)
        px, out = 100.0, []
        for k in range(1200):
            o, ch = px, [px]
            for _ in range(6):
                px *= math.exp(random.gauss(drift, 0.002))
                ch.append(px)
            out.append({"time": 1_700_000_000 + k * 3600, "open": o, "high": max(ch),
                        "low": min(ch), "close": px})
        return out
    spec = E.validate_spec({"direction": "long", "entry": {"long": [[
        {"left": {"ind": "close"}, "op": "crosses_above", "right": {"ind": "ema", "period": 20}}]]},
        "exit": {"stop_atr": 1.0, "take_profit_r": 2.0}})
    up = sum(E.backtest(spec, walk(0.0002, s), "EURUSD", costs=NOCOST, window=(210, 1200))
             ["metrics"]["expectancy_r"] for s in range(5))
    down = sum(E.backtest(spec, walk(-0.0002, s), "EURUSD", costs=NOCOST, window=(210, 1200))
               ["metrics"]["expectancy_r"] for s in range(5))
    assert up > 0 > down


def test_optimizer_reports_out_of_sample_and_leaderboard():
    p = ea_strategies.preset("fx-sniper")
    c = market_service.get_candles("EURUSD", "H1", 900)
    r = E.optimize(E.validate_spec(p["spec"]), c, "EURUSD", p["knobs"], min_trades=1)
    assert r["combinations_tested"] == 9
    assert set(r["best_params"]) == {"exit.stop_atr", "exit.take_profit_r"}
    assert "out_of_sample" in r and isinstance(r["overfit_warning"], bool)
    assert len(r["leaderboard"]) <= 8
