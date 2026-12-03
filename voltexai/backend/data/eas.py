"""
Voltex EA Fleet — the catalog of VoltexAI Expert Advisors (trading robots),
ordered most-advanced first. Every EA here is a real strategy in the VoltexAI
strategy engine (data/ea_strategies.py): it can be backtested, walk-forward
optimised and deployed to the fleet. "Self-optimizing" EAs re-tune their
parameters by walk-forward optimisation. Backtests are hypothetical, never a
promise of profit.
"""
from __future__ import annotations

SLOGANS = ["Every day a payday.", "Roadmap to Billionaires.",
           "Best-quality setups in the industry.", "Trade Smart · Trade Safe · Trade Consistently."]

# The advanced indicator stack bundled inside every Voltex EA.
INDICATORS = [
    "Market-structure & BOS/CHoCH", "Order blocks & Fair Value Gaps",
    "Liquidity sweeps & stop hunts", "Multi-timeframe trend engine",
    "Volatility (ATR) adaptive stops", "Session & killzone filters",
    "News/high-impact event filter", "Volume & delta confirmation",
    "Fibonacci OTE zones", "Smart risk & drawdown guard",
]

# Ordered most-advanced first.
FLEET = [
    {
        "id": "rl-alpha", "name": "RL Alpha", "tier": "Flagship",
        "tagline": "Six-factor confluence core that only fires on high-agreement setups.",
        "desc": "Our flagship. Scores trend, EMA stack, RSI zone, MACD and volatility "
                "on every bar and only trades when at least five agree, with a MACD "
                "trigger. Walk-forward optimisation re-tunes its thresholds and exits "
                "and checks them on unseen data.",
        "markets": ["Forex", "Gold", "Indices", "Crypto"], "timeframe": "M5–H4",
        "strategy": "Confluence scoring + walk-forward optimisation",
        "self_optimizing": True, "status": "Live", "accent": "#c2f53d",
        "highlights": ["Walk-forward self-tuning", "5-of-6 confluence filter",
                       "London/NY sessions", "Risk-based sizing"],
    },
    {
        "id": "gold-hydra", "name": "Gold Hydra", "tier": "Flagship",
        "tagline": "Multi-headed gold specialist — several strategies, one risk brain.",
        "desc": "A multi-strategy XAUUSD system: breakout, mean-reversion and "
                "liquidity-sweep heads share one risk budget, with stops sized from "
                "gold's own volatility (ATR).",
        "markets": ["Gold (XAUUSD)"], "timeframe": "M1–H1",
        "strategy": "Multi-strategy ensemble + liquidity model",
        "self_optimizing": True, "status": "Live", "accent": "#ffb547",
        "highlights": ["3 strategy heads", "ATR-sized stops",
                       "London/NY sessions", "0.75% risk per trade"],
    },
    {
        "id": "index-reaper", "name": "Index Reaper", "tier": "Advanced",
        "tagline": "NAS100 & US30 killzone sniper.",
        "desc": "Trades breakouts of the prior two-hour range during the New York index "
                "killzone, only with the 50 EMA trend, built for NAS100, US30 and SPX500.",
        "markets": ["Indices"], "timeframe": "M5–M30",
        "strategy": "ICT killzone + order blocks",
        "self_optimizing": False, "status": "Live", "accent": "#4d7cff",
        "highlights": ["NY killzone timing", "Range breakouts", "Time-boxed exits"],
    },
    {
        "id": "fx-sniper", "name": "FX Sniper", "tier": "Advanced",
        "tagline": "Precision forex-majors entries with tight risk.",
        "desc": "Trend-pullback entries on the FX majors: trades only in the direction of "
                "the 50/200 EMA trend, one position at a time, with ATR-based stops.",
        "markets": ["Forex majors"], "timeframe": "M15–H4",
        "strategy": "Confluence sniper + MTF trend",
        "self_optimizing": False, "status": "Live", "accent": "#45e0a0",
        "highlights": ["50/200 EMA trend filter", "ATR stops", "RSI pullback entries"],
    },
    {
        "id": "session-surge", "name": "Session Surge", "tier": "Pro",
        "tagline": "Rides London & New York opens.",
        "desc": "Momentum breakouts around the London and New York session opens with "
                "a volatility-expansion filter.",
        "markets": ["Forex", "Indices"], "timeframe": "M5–M15",
        "strategy": "Session breakout + volatility expansion",
        "self_optimizing": False, "status": "Live", "accent": "#a06bff",
        "highlights": ["Session timing", "Breakout filter", "Volatility filter"],
    },
    {
        "id": "grid-guardian", "name": "Grid Guardian", "tier": "Pro",
        "tagline": "Smart recovery grid with a hard risk cap.",
        "desc": "A disciplined, capped grid/recovery system with equity-stop "
                "protection — recovery without the blow-up risk of classic grids.",
        "markets": ["Forex"], "timeframe": "M15–H1",
        "strategy": "Capped grid + equity stop",
        "self_optimizing": False, "status": "Live", "accent": "#4dd0e1",
        "highlights": ["Hard basket stop", "Max 3 entries", "ATR spacing"],
    },
    {
        "id": "crypto-nomad", "name": "Crypto Nomad", "tier": "Pro",
        "tagline": "24/7 BTC & ETH trend rider.",
        "desc": "Round-the-clock crypto trend-following on BTC and ETH with "
                "volatility-scaled sizing.",
        "markets": ["Crypto"], "timeframe": "M15–H4",
        "strategy": "Trend-following + volatility sizing",
        "self_optimizing": False, "status": "Live", "accent": "#ff5560",
        "highlights": ["24/7 operation", "Vol-scaled sizing", "Trend filter"],
    },
    {
        "id": "futures-phantom", "name": "Futures Phantom", "tier": "Advanced",
        "tagline": "Index-futures momentum, New York session — self-optimizing.",
        "desc": "Momentum breakouts on NQ/ES confirmed by the confluence score, with a "
                "trailing stop. Pairs with the upcoming Voltex futures prop-firm programme.",
        "markets": ["Futures"], "timeframe": "M1–M30",
        "strategy": "Confluence momentum + walk-forward optimisation",
        "self_optimizing": True, "status": "Live", "accent": "#c2f53d",
        "highlights": ["Index futures", "Walk-forward tuned", "Trailing stop"],
    },
]

TIERS = ["Flagship", "Advanced", "Pro"]


def fleet() -> dict:
    from .ea_strategies import PRESETS
    eas = []
    for ea in FLEET:
        p = PRESETS.get(ea["id"], {})
        eas.append({**ea, "engine": p.get("engine"), "default_symbol": p.get("symbol"),
                    "default_timeframe": p.get("timeframe"),
                    "backtestable": ea["id"] in PRESETS})
    return {"slogans": SLOGANS, "indicators": INDICATORS, "tiers": TIERS,
            "count": len(eas), "eas": eas}
