"""VoltexAI - saved strategies and the live EA fleet.

UserStrategy   a strategy built in the Strategy Builder (spec JSON + last backtest).
EADeployment   one EA or saved strategy running on a symbol/timeframe for a user.
EAFleetTrade   a closed trade made by a deployment (the fleet's track record).
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text

from ..database import Base


class UserStrategy(Base):
    __tablename__ = "user_strategies"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(80), nullable=False)
    spec = Column(Text, nullable=False)                  # validated strategy JSON
    based_on = Column(String(40), nullable=True)         # EA preset it started from
    symbol = Column(String(20), nullable=True)
    timeframe = Column(String(4), nullable=True)
    last_backtest = Column(Text, nullable=True)          # JSON metrics summary
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow,
                        nullable=False)


class EADeployment(Base):
    __tablename__ = "ea_deployments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    ea_id = Column(String(40), nullable=True)            # fleet preset id
    strategy_id = Column(Integer, nullable=True)         # or a saved UserStrategy
    name = Column(String(80), nullable=False)
    symbol = Column(String(20), nullable=False)
    timeframe = Column(String(4), nullable=False)
    spec = Column(Text, nullable=False)                  # frozen copy of the rules
    status = Column(String(10), default="active", nullable=False, index=True)  # active|paused|stopped
    state = Column(Text, nullable=True)                  # JSON: open position, last bar
    trades = Column(Integer, default=0, nullable=False)
    wins = Column(Integer, default=0, nullable=False)
    realized_pnl = Column(Float, default=0.0, nullable=False)
    last_run_at = Column(DateTime, nullable=True)
    last_message = Column(String(300), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class EAFleetTrade(Base):
    __tablename__ = "ea_fleet_trades"

    id = Column(Integer, primary_key=True, index=True)
    deployment_id = Column(Integer, ForeignKey("ea_deployments.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    symbol = Column(String(20), nullable=False)
    side = Column(String(5), nullable=False)
    units = Column(Float, nullable=False)
    entry = Column(Float, nullable=False)
    exit = Column(Float, nullable=False)
    pnl = Column(Float, nullable=False)
    r = Column(Float, nullable=False)
    reason = Column(String(20), nullable=False)
    opened_at = Column(DateTime, nullable=False)
    closed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
