"""Create, verify and revoke personal access tokens for the hosted MCP server."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import McpToken, User

PREFIX = "vxm_"
MAX_ACTIVE = 5
_TOUCH_EVERY = timedelta(minutes=5)     # don't write last_used_at on every call


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def token_dict(t: McpToken) -> dict:
    return {"id": t.id, "name": t.name, "prefix": t.prefix,
            "created_at": t.created_at.isoformat() + "Z",
            "last_used_at": t.last_used_at.isoformat() + "Z" if t.last_used_at else None}


def active(db: Session, user: User) -> list[McpToken]:
    return (db.query(McpToken)
              .filter(McpToken.user_id == user.id, McpToken.revoked_at.is_(None))
              .order_by(McpToken.created_at.desc()).all())


def create(db: Session, user: User, name: str) -> tuple[McpToken, str]:
    """Returns the row and the plaintext token, which is never stored or shown again."""
    if len(active(db, user)) >= MAX_ACTIVE:
        raise HTTPException(409, f"You already have {MAX_ACTIVE} active tokens. "
                                 "Revoke one first.")
    token = PREFIX + secrets.token_urlsafe(32)
    row = McpToken(user_id=user.id, name=(name or "MCP client").strip()[:60] or "MCP client",
                   prefix=token[:10], token_hash=_hash(token))
    db.add(row)
    db.commit()
    db.refresh(row)
    return row, token


def revoke(db: Session, user: User, token_id: int) -> None:
    row = (db.query(McpToken)
             .filter(McpToken.id == token_id, McpToken.user_id == user.id).first())
    if not row:
        raise HTTPException(404, "Token not found")
    if not row.revoked_at:
        row.revoked_at = datetime.utcnow()
        db.commit()


def user_for(db: Session, token: str | None) -> User | None:
    """The active user a token belongs to, or None."""
    if not token or not token.startswith(PREFIX):
        return None
    row = (db.query(McpToken)
             .filter(McpToken.token_hash == _hash(token), McpToken.revoked_at.is_(None))
             .first())
    if not row:
        return None
    user = db.get(User, row.user_id)
    if not user or not getattr(user, "is_active", True):
        return None
    now = datetime.utcnow()
    if not row.last_used_at or now - row.last_used_at > _TOUCH_EVERY:
        row.last_used_at = now
        db.commit()
    return user
