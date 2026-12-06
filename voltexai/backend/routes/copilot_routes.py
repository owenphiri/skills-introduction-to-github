"""
VoltexAI - AI Copilot routes (auth required)
GET  /api/copilot/status                    - is the Copilot live, which model, broker mode
POST /api/copilot/stream                    - SSE: Claude + trading tools for one message
GET  /api/copilot/proposals                 - the trader's trade proposals (newest first)
POST /api/copilot/proposals/{id}/confirm    - execute a pending proposal (trader action)
POST /api/copilot/proposals/{id}/reject     - discard a pending proposal

The Copilot can only *propose* trades. An order reaches the broker only through
/confirm, which re-checks ownership, expiry, plan, KYC, data quality and the risk
cap at the moment the trader presses the button.
"""
import json
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal, get_db
from ..middleware.auth_middleware import get_current_user
from ..middleware.rate_limit import check_and_increment, remaining_for
from ..models import Conversation, Message, TradeProposal, User
from ..services import copilot_agent, copilot_tools
from ..services.execution_service import get_broker
from .trade_routes import _require_paid

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/copilot", tags=["copilot"])


class CopilotIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: Optional[int] = None


def _account_mode(broker) -> str:
    if getattr(broker, "is_live", False):
        return "live"
    return "practice" if broker.name in ("oanda", "alpaca", "router") else "paper"


@router.get("/candles")
async def candles(symbol: str, timeframe: str = "H1", count: int = 150):
    """Candles from the same source the Copilot analyses (public, cached), so the
    level-overlay chart and the Copilot's levels always agree."""
    from ..services import live_analysis
    sym, tf, err = live_analysis._check(symbol, timeframe)
    if err:
        raise HTTPException(422, err["error"])
    rows, src = await live_analysis.fetch_candles(sym, tf, max(60, min(count, 300)))
    from ..services.market_service import _dp
    return {"symbol": sym, "timeframe": tf, "data_source": src, "decimals": _dp(sym),
            "candles": [{"time": c["time"], "open": c["open"], "high": c["high"],
                         "low": c["low"], "close": c["close"]} for c in rows]}


@router.get("/status")
def status(user: User = Depends(get_current_user)):
    broker = get_broker()
    return {
        "ai_configured": copilot_agent.ai_configured(),
        "model": settings.CLAUDE_MODEL,
        "effort": settings.COPILOT_EFFORT,
        "broker": broker.name,
        "account_mode": _account_mode(broker),
        "execution_enabled": settings.COPILOT_EXECUTION_ENABLED,
        "max_risk_pct": settings.COPILOT_MAX_RISK_PCT,
        "proposal_ttl_min": settings.COPILOT_PROPOSAL_TTL_MIN,
        "live_market_data": bool(settings.MARKET_DATA_PROVIDER != "synthetic" and (
            settings.TWELVEDATA_API_KEY or settings.ALPHAVANTAGE_API_KEY)),
        "tools": copilot_tools.TOOL_NAMES,
        "quota": remaining_for(user),
    }


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, default=str)}\n\n"


@router.post("/stream")
async def stream(data: CopilotIn, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    check_and_increment(user)
    if data.conversation_id:
        convo = (db.query(Conversation)
                   .filter(Conversation.id == data.conversation_id,
                           Conversation.user_id == user.id).first())
        if not convo:
            raise HTTPException(404, "Conversation not found")
    else:
        convo = Conversation(user_id=user.id, mode="copilot", title="New conversation")
        db.add(convo)
        db.commit()
        db.refresh(convo)
    # Text-only history: tool traffic from earlier questions is not replayed.
    history = [{"role": m.role, "content": m.content} for m in convo.messages
               if m.content][-20:]
    convo_id, user_id, message = convo.id, user.id, data.message

    async def events():
        # The streaming body outlives the request-scoped session, so it owns one.
        sdb = SessionLocal()
        try:
            me = sdb.get(User, user_id)
            ctx = copilot_tools.ToolContext(db=sdb, user=me, conversation_id=convo_id)
            final_text, t_in, t_out = "", 0, 0
            async for ev in copilot_agent.run(ctx, history, message):
                if ev["type"] == "done":
                    final_text, t_in, t_out = ev["text"], ev["tokens_in"], ev["tokens_out"]
                yield _sse(ev)
            if final_text:
                c = sdb.get(Conversation, convo_id)
                sdb.add(Message(conversation_id=convo_id, role="user", content=message))
                sdb.add(Message(conversation_id=convo_id, role="assistant",
                                content=final_text, tokens_in=t_in, tokens_out=t_out))
                if c and c.title == "New conversation":
                    c.title = (message[:60] + "…") if len(message) > 60 else message
                sdb.commit()
        except Exception:
            logger.exception("Copilot stream failed")
            yield _sse({"type": "error", "message": "The Copilot hit an internal error."})
        finally:
            sdb.close()

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"X-Conversation-Id": str(convo_id),
                                      "Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})


def _expire_stale(db: Session, user_id: int) -> None:
    now = datetime.utcnow()
    stale = (db.query(TradeProposal)
               .filter(TradeProposal.user_id == user_id, TradeProposal.status == "pending",
                       TradeProposal.expires_at < now).all())
    for p in stale:
        p.status, p.decided_at = "expired", now
    if stale:
        db.commit()


@router.get("/proposals")
def proposals(status: Optional[str] = None, limit: int = 20,
              user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _expire_stale(db, user.id)
    q = db.query(TradeProposal).filter(TradeProposal.user_id == user.id)
    if status:
        q = q.filter(TradeProposal.status == status)
    rows = q.order_by(TradeProposal.id.desc()).limit(max(1, min(limit, 100))).all()
    return {"proposals": [copilot_tools.proposal_dict(p) for p in rows]}


def _owned_pending(db: Session, user: User, proposal_id: int) -> TradeProposal:
    p = (db.query(TradeProposal)
           .filter(TradeProposal.id == proposal_id, TradeProposal.user_id == user.id).first())
    if not p:
        raise HTTPException(404, "Proposal not found")
    if p.status != "pending":
        raise HTTPException(409, f"Proposal is already {p.status}.")
    if p.expires_at < datetime.utcnow():
        p.status, p.decided_at = "expired", datetime.utcnow()
        db.commit()
        raise HTTPException(410, "This proposal expired. Ask the Copilot for a fresh one.")
    return p


@router.post("/proposals/{proposal_id}/confirm")
async def confirm(proposal_id: int, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    if not settings.COPILOT_EXECUTION_ENABLED:
        raise HTTPException(403, "Copilot execution is turned off on this server.")
    p = _owned_pending(db, user, proposal_id)
    _require_paid(user)
    broker = get_broker()
    is_live = bool(getattr(broker, "is_live", False))
    if is_live and settings.REQUIRE_KYC_FOR_LIVE:
        from .kyc_routes import get_kyc_status
        if get_kyc_status(db, user) != "approved":
            raise HTTPException(403, "Identity verification (KYC) is required before "
                                     "live trading.")
    if is_live and "synthetic" in (p.data_source or "synthetic"):
        raise HTTPException(409, "This proposal was built from simulated prices and cannot "
                                 "be sent to a live-money account.")
    if p.risk_percent > settings.COPILOT_MAX_RISK_PCT:
        raise HTTPException(422, f"Risk {p.risk_percent}% exceeds the "
                                 f"{settings.COPILOT_MAX_RISK_PCT}% cap.")
    note = f"copilot#{p.id} SL {p.stop_loss} TP {p.take_profit}"
    try:
        order = await broker.place_order(
            db, user, symbol=p.symbol, side=p.side, qty=p.qty, order_type=p.order_type,
            limit_price=p.limit_price, note=note[:255],
            stop_loss=p.stop_loss, take_profit=p.take_profit)
    except HTTPException as e:
        p.status, p.error, p.decided_at = "failed", str(e.detail)[:300], datetime.utcnow()
        db.commit()
        raise
    except Exception as e:
        logger.exception("Copilot order failed")
        p.status, p.error, p.decided_at = "failed", str(e)[:300], datetime.utcnow()
        db.commit()
        raise HTTPException(502, f"Broker error: {e}")
    p.status, p.decided_at = "executed", datetime.utcnow()
    p.order_ref = str(order.get("id", ""))[:80]
    p.broker, p.is_live = broker.name, 1 if is_live else 0
    db.commit()
    venue = order.get("venue") or broker.name
    from ..data.instruments import get_instrument
    is_stock = (get_instrument(p.symbol) or {}).get("asset_class") == "stocks"
    attached = venue in ("oanda", "paper") or (venue == "alpaca" and is_stock and p.qty.is_integer())
    return {
        "proposal": copilot_tools.proposal_dict(p), "order": order,
        "protection": ("Stop loss and take profit were sent with the order."
                       if attached else
                       f"Stop loss and take profit are recorded on the order note but "
                       f"were not attached at the {venue} venue; it will not close the "
                       f"position at those levels automatically."),
    }


@router.post("/proposals/{proposal_id}/reject")
def reject(proposal_id: int, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    p = _owned_pending(db, user, proposal_id)
    p.status, p.decided_at = "rejected", datetime.utcnow()
    db.commit()
    return {"proposal": copilot_tools.proposal_dict(p)}
