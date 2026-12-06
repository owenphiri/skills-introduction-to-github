"""Personal access tokens and connection details for the hosted MCP server (/mcp)."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..middleware.auth_middleware import get_current_user
from ..models import User
from ..services import hosted_mcp, mcp_tokens

router = APIRouter(prefix="/api/mcp", tags=["mcp"])


class TokenIn(BaseModel):
    name: str = Field(default="MCP client", max_length=60)


@router.get("/info")
def info():
    """Public: what the hosted MCP server offers (no account data)."""
    return {
        "enabled": settings.HOSTED_MCP_ENABLED,
        "url": f"{settings.BASE_URL.rstrip('/')}/mcp",
        "transport": "streamable-http",
        "auth": "Authorization: Bearer <personal access token>",
        "live_execution": settings.HOSTED_MCP_ALLOW_LIVE,
        "tools": [{"name": t["name"], "description": t["description"]}
                  for t in hosted_mcp.tool_specs()],
    }


@router.get("/tokens")
def list_tokens(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"tokens": [mcp_tokens.token_dict(t) for t in mcp_tokens.active(db, user)],
            "max": mcp_tokens.MAX_ACTIVE}


@router.post("/tokens", status_code=201)
def create_token(data: TokenIn, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    row, token = mcp_tokens.create(db, user, data.name)
    return {**mcp_tokens.token_dict(row), "token": token,
            "note": "Copy this token now. It won't be shown again."}


@router.delete("/tokens/{token_id}", status_code=204)
def revoke_token(token_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    mcp_tokens.revoke(db, user, token_id)
