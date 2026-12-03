"""
VoltexAI - command bar
POST /api/command/interpret   free text -> one validated app action (Claude, auth)
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..middleware.auth_middleware import get_current_user
from ..middleware.rate_limit import check_and_increment
from ..models import User
from ..services import command_ai

router = APIRouter(prefix="/api/command", tags=["command"])


class CommandIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


@router.post("/interpret")
async def interpret(data: CommandIn, user: User = Depends(get_current_user)):
    remaining = check_and_increment(user)
    try:
        action = await command_ai.interpret(data.text.strip())
    except command_ai.CommandError as e:
        raise HTTPException(503, str(e))
    return {"action": action, "quota_remaining": remaining}
