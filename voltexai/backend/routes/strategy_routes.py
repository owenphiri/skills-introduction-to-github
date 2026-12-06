"""
VoltexAI - Strategy Builder, backtesting and the EA Fleet.

Public
  GET  /api/strategies/catalog                     builder vocabulary + fleet presets
  GET  /api/strategies/presets/{ea_id}/backtest    walk-forward backtest of a fleet EA
Auth
  POST /api/strategies/backtest                    backtest any strategy spec
  POST /api/strategies/optimize                    walk-forward optimisation (Trader+)
  GET/POST /api/strategies, PUT/DELETE /api/strategies/{id}   saved strategies
  GET  /api/fleet                                  my deployments + recent fleet trades
  POST /api/fleet/deploy                           deploy an EA or saved strategy (Pro+)
  POST /api/fleet/{id}/pause | /resume             pause / resume a deployment
  DELETE /api/fleet/{id}                           stop it (closes any open position)
  POST /api/fleet/run                              run my active deployments now
"""
import json
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import settings
from ..data import ea_strategies
from ..data.eas import FLEET
from ..database import get_db
from ..middleware.auth_middleware import get_current_user
from ..models import EADeployment, EAFleetTrade, PlanTier, User, UserStrategy
from ..services import fleet_service, live_analysis, strategy_engine as E
from ..services.execution_service import get_broker

router = APIRouter(tags=["strategies"])

DISCLAIMER = ("Hypothetical, simulated results. Backtests are computed with hindsight "
              "on past data, include modelled spread/slippage but not every real-world "
              "cost or fill, and do not guarantee future results. Results on the "
              "simulated feed say nothing about real-market performance.")
_EA_NAMES = {e["id"]: e["name"] for e in FLEET}
_PRESET_CACHE: dict[tuple, tuple[float, dict]] = {}
PRESET_TTL = 600


def _require(user: User, tier: PlanTier, what: str) -> None:
    plan = user.subscription.plan if user.subscription else PlanTier.FREE
    if not plan.at_least(tier):
        raise HTTPException(402, f"{what} needs the {tier.value.title()} plan or higher.")


def _spec_or_422(spec: dict) -> dict:
    try:
        return E.validate_spec(spec)
    except E.SpecError as e:
        raise HTTPException(422, f"Strategy error: {e}")


async def _candles(symbol: str, timeframe: str, bars: int) -> tuple[str, str, list, str]:
    sym, tf, err = live_analysis._check(symbol, timeframe)
    if err:
        raise HTTPException(422, err["error"])
    bars = max(E.LIMITS["bars_min"] + 150, min(int(bars), E.LIMITS["bars_max"]))
    candles, src = await live_analysis.fetch_candles(sym, tf, bars)
    if len(candles) < 300:
        raise HTTPException(503, "Not enough candle history for a backtest.")
    return sym, tf, candles, src


def _wrap(result: dict, sym: str, tf: str, src: str, spec: dict) -> dict:
    return {"symbol": sym, "timeframe": tf, "data_source": src,
            "simulated_data": src == "synthetic", "strategy": spec,
            **result, "disclaimer": DISCLAIMER}


# ----------------------------- public -----------------------------

@router.get("/api/strategies/catalog")
def catalog():
    presets = []
    for ea in FLEET:
        p = ea_strategies.preset(ea["id"])
        if p:
            presets.append({"ea_id": ea["id"], "name": ea["name"], "tier": ea["tier"],
                            "symbol": p["symbol"], "timeframe": p["timeframe"],
                            "engine": p["engine"], "spec": E.validate_spec(p["spec"]),
                            "knobs": p["knobs"]})
    return {**E.catalog(), "presets": presets, "disclaimer": DISCLAIMER}


@router.get("/api/strategies/presets/{ea_id}/backtest")
async def preset_backtest(ea_id: str, symbol: Optional[str] = None,
                          timeframe: Optional[str] = None, bars: int = Query(1500, ge=450, le=3000)):
    p = ea_strategies.preset(ea_id)
    if not p:
        raise HTTPException(404, "Unknown EA")
    spec = E.validate_spec(p["spec"])
    sym, tf, candles, src = await _candles(symbol or p["symbol"], timeframe or p["timeframe"], bars)
    key = (ea_id, sym, tf, bars, src, candles[-1]["time"])
    hit = _PRESET_CACHE.get(key)
    if hit and time.time() - hit[0] < PRESET_TTL:
        return hit[1]
    res = E.walk_forward(spec, candles, sym)
    res["trades"] = res["trades"][-50:]
    out = _wrap(res, sym, tf, src, spec) | {"ea_id": ea_id, "engine": p["engine"]}
    _PRESET_CACHE[key] = (time.time(), out)
    return out


# ----------------------------- builder -----------------------------

class CostsIn(BaseModel):
    spread: float = Field(ge=0)
    slippage: float = Field(ge=0)
    commission_bps: float = Field(default=0.0, ge=0, le=100)


class BacktestIn(BaseModel):
    spec: dict
    symbol: str = "EURUSD"
    timeframe: str = "H1"
    bars: int = Field(default=1500, ge=450, le=3000)
    costs: Optional[CostsIn] = None
    include_candles: bool = False


@router.post("/api/strategies/backtest")
async def backtest(data: BacktestIn, user: User = Depends(get_current_user)):
    spec = _spec_or_422(data.spec)
    sym, tf, candles, src = await _candles(data.symbol, data.timeframe, data.bars)
    res = E.walk_forward(spec, candles, sym, costs=data.costs.model_dump() if data.costs else None)
    out = _wrap(res, sym, tf, src, spec)
    if data.include_candles:
        out["candles"] = [{k: c[k] for k in ("time", "open", "high", "low", "close")}
                          for c in candles[-800:]]
    return out


class OptimizeIn(BaseModel):
    spec: dict
    symbol: str = "EURUSD"
    timeframe: str = "H1"
    bars: int = Field(default=1500, ge=450, le=3000)
    knobs: list[dict] = Field(min_length=1, max_length=4)


@router.post("/api/strategies/optimize")
async def optimize(data: OptimizeIn, user: User = Depends(get_current_user)):
    _require(user, PlanTier.TRADER, "Walk-forward optimisation")
    spec = _spec_or_422(data.spec)
    for k in data.knobs:
        paths = k.get("paths") or ([k["path"]] if k.get("path") else [])
        vals = k.get("values")
        if not paths or not isinstance(vals, list) or not vals or len(vals) > 8:
            raise HTTPException(422, "Each knob needs a path (or paths) and 1-8 values.")
    sym, tf, candles, src = await _candles(data.symbol, data.timeframe, data.bars)
    try:
        res = E.optimize(spec, candles, sym, data.knobs)
    except E.SpecError as e:
        raise HTTPException(422, f"Optimisation error: {e}")
    return {"symbol": sym, "timeframe": tf, "data_source": src,
            "simulated_data": src == "synthetic", **res, "disclaimer": DISCLAIMER}


class StrategyIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    spec: dict
    based_on: Optional[str] = Field(default=None, max_length=40)
    symbol: Optional[str] = Field(default=None, max_length=20)
    timeframe: Optional[str] = Field(default=None, max_length=4)
    last_backtest: Optional[dict] = None


def _strategy_dict(s: UserStrategy) -> dict:
    return {"id": s.id, "name": s.name, "spec": json.loads(s.spec), "based_on": s.based_on,
            "symbol": s.symbol, "timeframe": s.timeframe,
            "last_backtest": json.loads(s.last_backtest) if s.last_backtest else None,
            "updated_at": s.updated_at.isoformat() if s.updated_at else None}


def _owned_strategy(db: Session, user: User, sid: int) -> UserStrategy:
    s = db.query(UserStrategy).filter(UserStrategy.id == sid,
                                      UserStrategy.user_id == user.id).first()
    if not s:
        raise HTTPException(404, "Strategy not found")
    return s


@router.get("/api/strategies")
def list_strategies(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (db.query(UserStrategy).filter(UserStrategy.user_id == user.id)
              .order_by(UserStrategy.updated_at.desc()).limit(50).all())
    return {"strategies": [_strategy_dict(s) for s in rows]}


@router.post("/api/strategies", status_code=201)
def create_strategy(data: StrategyIn, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    spec = _spec_or_422({**data.spec, "name": data.name})
    if db.query(UserStrategy).filter(UserStrategy.user_id == user.id).count() >= 50:
        raise HTTPException(409, "You can save up to 50 strategies.")
    s = UserStrategy(user_id=user.id, name=data.name, spec=json.dumps(spec),
                     based_on=data.based_on, symbol=data.symbol, timeframe=data.timeframe,
                     last_backtest=json.dumps(data.last_backtest) if data.last_backtest else None)
    db.add(s)
    db.commit()
    db.refresh(s)
    return _strategy_dict(s)


@router.put("/api/strategies/{sid}")
def update_strategy(sid: int, data: StrategyIn, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    s = _owned_strategy(db, user, sid)
    s.name, s.spec = data.name, json.dumps(_spec_or_422({**data.spec, "name": data.name}))
    s.symbol, s.timeframe, s.based_on = data.symbol, data.timeframe, data.based_on
    if data.last_backtest is not None:
        s.last_backtest = json.dumps(data.last_backtest)
    db.commit()
    return _strategy_dict(s)


@router.delete("/api/strategies/{sid}", status_code=204)
def delete_strategy(sid: int, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    db.delete(_owned_strategy(db, user, sid))
    db.commit()


# ----------------------------- fleet -----------------------------

class DeployIn(BaseModel):
    ea_id: Optional[str] = None
    strategy_id: Optional[int] = None
    symbol: Optional[str] = None
    timeframe: Optional[str] = None
    risk_pct: Optional[float] = Field(default=None, ge=0.1, le=5.0)


def _owned_deployment(db: Session, user: User, did: int) -> EADeployment:
    d = db.query(EADeployment).filter(EADeployment.id == did,
                                      EADeployment.user_id == user.id).first()
    if not d:
        raise HTTPException(404, "Deployment not found")
    return d


@router.get("/api/fleet/review")
def fleet_daily_review(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Last 24h of the fleet in plain English: engine numbers, Claude's explanation."""
    from ..middleware.rate_limit import check_and_increment
    from ..services import fleet_review
    return fleet_review.review(db, user, on_ai_call=lambda: check_and_increment(user))


@router.get("/api/fleet")
def my_fleet(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    deps = (db.query(EADeployment).filter(EADeployment.user_id == user.id,
                                          EADeployment.status != "stopped")
              .order_by(EADeployment.id.desc()).all())
    trades = (db.query(EAFleetTrade).filter(EAFleetTrade.user_id == user.id)
                .order_by(EAFleetTrade.id.desc()).limit(30).all())
    broker = get_broker()
    return {
        "deployments": [fleet_service.deployment_dict(d) for d in deps],
        "trades": [{"id": t.id, "deployment_id": t.deployment_id, "symbol": t.symbol,
                    "side": t.side, "units": t.units, "entry": t.entry, "exit": t.exit,
                    "pnl": t.pnl, "r": t.r, "reason": t.reason,
                    "closed_at": t.closed_at.isoformat()} for t in trades],
        "broker": broker.name, "is_live": bool(getattr(broker, "is_live", False)),
        "allow_live": settings.FLEET_ALLOW_LIVE,
        "max_deployments": settings.FLEET_MAX_DEPLOYMENTS,
    }


@router.post("/api/fleet/deploy", status_code=201)
def deploy(data: DeployIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require(user, PlanTier.PRO, "Deploying EAs to the fleet")
    if bool(data.ea_id) == bool(data.strategy_id):
        raise HTTPException(422, "Give exactly one of ea_id or strategy_id.")
    active = db.query(EADeployment).filter(EADeployment.user_id == user.id,
                                           EADeployment.status != "stopped").count()
    if active >= settings.FLEET_MAX_DEPLOYMENTS:
        raise HTTPException(409, f"Fleet limit reached ({settings.FLEET_MAX_DEPLOYMENTS}).")
    if data.ea_id:
        p = ea_strategies.preset(data.ea_id)
        if not p:
            raise HTTPException(404, "Unknown EA")
        spec, name = p["spec"], _EA_NAMES.get(data.ea_id, data.ea_id)
        symbol, tf = data.symbol or p["symbol"], data.timeframe or p["timeframe"]
    else:
        s = _owned_strategy(db, user, data.strategy_id)
        spec, name = json.loads(s.spec), s.name
        symbol, tf = data.symbol or s.symbol or "EURUSD", data.timeframe or s.timeframe or "H1"
    if data.risk_pct:
        spec = {**spec, "risk": {**(spec.get("risk") or {}), "risk_pct": data.risk_pct}}
    spec = _spec_or_422(spec)
    sym, tf_ok, err = live_analysis._check(symbol, tf)
    if err:
        raise HTTPException(422, err["error"])
    d = EADeployment(user_id=user.id, ea_id=data.ea_id, strategy_id=data.strategy_id,
                     name=name, symbol=sym, timeframe=tf_ok, spec=json.dumps(spec),
                     last_message="deployed — waiting for the first run")
    db.add(d)
    db.commit()
    db.refresh(d)
    return fleet_service.deployment_dict(d)


@router.post("/api/fleet/{did}/pause")
def pause(did: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _owned_deployment(db, user, did)
    if d.status == "stopped":
        raise HTTPException(409, "This deployment is stopped.")
    d.status = "paused"
    db.commit()
    return fleet_service.deployment_dict(d)


@router.post("/api/fleet/{did}/resume")
def resume(did: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require(user, PlanTier.PRO, "Running EAs")
    d = _owned_deployment(db, user, did)
    if d.status == "stopped":
        raise HTTPException(409, "This deployment is stopped.")
    d.status = "active"
    db.commit()
    return fleet_service.deployment_dict(d)


@router.delete("/api/fleet/{did}")
async def stop(did: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _owned_deployment(db, user, did)
    msg = await fleet_service.close_deployment_position(db, user, d)
    d.status = "stopped"
    d.last_message = msg or "stopped"
    db.commit()
    return {"stopped": d.id, "closed_position": msg}


@router.post("/api/fleet/run")
async def run_now(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require(user, PlanTier.PRO, "Running EAs")
    return await fleet_service.run_cycle(db, user_id=user.id)
