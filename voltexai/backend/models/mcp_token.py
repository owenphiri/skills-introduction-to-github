"""VoltexAI - personal access tokens for the hosted MCP server (/mcp).

A trader creates a token on the Account page and gives it to their MCP client
(Claude Code, Cursor, ...). Only a SHA-256 hash is stored; the token itself is
shown once at creation. Revoking a token cuts that client off immediately.
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String

from ..database import Base


class McpToken(Base):
    __tablename__ = "mcp_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(60), nullable=False)
    prefix = Column(String(16), nullable=False)               # shown in the UI, e.g. vxm_a1b2c3
    token_hash = Column(String(64), unique=True, index=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_used_at = Column(DateTime, nullable=True)
    revoked_at = Column(DateTime, nullable=True)
