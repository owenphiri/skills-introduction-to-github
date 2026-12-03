"""VoltexAI - AI Copilot trade proposals.

The Copilot can analyse and *propose* a trade, but it can never place one on its
own. A proposal is stored here as `pending`; only the trader's explicit confirm
(POST /api/copilot/proposals/{id}/confirm) sends it to the broker, after the
server re-checks plan, KYC, expiry and risk limits.
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text

from ..database import Base


class TradeProposal(Base):
    __tablename__ = "copilot_trade_proposals"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    conversation_id = Column(Integer, nullable=True)

    symbol = Column(String(20), nullable=False)
    side = Column(String(4), nullable=False)                 # buy | sell
    order_type = Column(String(8), default="market", nullable=False)
    qty = Column(Float, nullable=False)
    entry = Column(Float, nullable=False)                    # reference / limit price
    limit_price = Column(Float, nullable=True)
    stop_loss = Column(Float, nullable=False)
    take_profit = Column(Float, nullable=True)
    risk_percent = Column(Float, nullable=False)
    risk_amount = Column(Float, nullable=False)              # USD lost if the stop is hit
    reward_risk = Column(Float, nullable=True)
    timeframe = Column(String(4), nullable=True)
    grade = Column(String(3), nullable=True)
    rationale = Column(Text, nullable=False)
    checklist = Column(Text, nullable=False)                 # JSON list of checks
    data_source = Column(String(40), nullable=True)

    # pending | executed | rejected | expired | failed
    status = Column(String(10), default="pending", nullable=False, index=True)
    broker = Column(String(20), nullable=True)
    is_live = Column(Integer, default=0, nullable=False)     # 1 if sent to a live-money venue
    order_ref = Column(String(80), nullable=True)
    error = Column(String(300), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    decided_at = Column(DateTime, nullable=True)
