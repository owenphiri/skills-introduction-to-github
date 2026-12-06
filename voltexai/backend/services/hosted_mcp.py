"""
Hosted MCP server, served by the API at /mcp (MCP streamable HTTP, stateless).

A trader connects their own MCP client (Claude Code, Cursor, ...) with a
personal access token from the Account page. Every tool acts on that trader's
VoltexAI account only.

The tools are the AI Copilot's tools (services/copilot_tools), so the in-app
Copilot and an external Claude see the same analysis and the same safety
checks. Trading stays two-step: `propose_trade` stores a proposal; nothing
reaches a broker until `confirm_trade`, which runs the same checks as the
Copilot's Confirm button (plan, KYC, expiry, risk cap). On a live-money broker,
confirm_trade is refused unless the operator sets HOSTED_MCP_ALLOW_LIVE=true.
"""
from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import HTTPException
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.responses import JSONResponse

from ..config import settings
from ..database import SessionLocal
from ..models import TradeProposal
from . import copilot_tools, mcp_tokens
from .copilot_tools import ToolContext
from .execution_service import get_broker

logger = logging.getLogger(__name__)


class _DropClosedStreamNoise(logging.Filter):
    """mcp 1.12 logs 'Error in message router' with anyio.ClosedResourceError after
    every stateless JSON response, once the response has already been sent. Drop
    exactly that record; every other error still logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        import anyio
        exc = record.exc_info[1] if record.exc_info else None
        return not (record.getMessage() == "Error in message router"
                    and isinstance(exc, anyio.ClosedResourceError))


logging.getLogger("mcp.server.streamable_http").addFilter(_DropClosedStreamNoise())

# Copilot tools that only drive the in-app UI are left out.
_UI_ONLY = {"show_on_chart"}

_EXTRA_TOOLS = [
    {"name": "list_trade_proposals",
     "description": "Your pending trade proposals (newest first), with the checklist each "
                    "one passed or failed. Use before confirm_trade.",
     "input_schema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "confirm_trade",
     "description": "Send a pending proposal to the broker. Only call this after the trader "
                    "has explicitly said to place that specific trade. The server re-checks "
                    "plan, expiry, KYC and the risk cap, and attaches the stop and target.",
     "input_schema": {"type": "object", "additionalProperties": False,
                      "properties": {"proposal_id": {"type": "integer", "minimum": 1}},
                      "required": ["proposal_id"]}},
    {"name": "reject_trade",
     "description": "Discard a pending proposal.",
     "input_schema": {"type": "object", "additionalProperties": False,
                      "properties": {"proposal_id": {"type": "integer", "minimum": 1}},
                      "required": ["proposal_id"]}},
]

INSTRUCTIONS = (
    "VoltexAI trading tools for one trader's account. Analysis tools use live market "
    "data when the server has a data key; every result says where its data came from "
    "(data_source) and 'synthetic' means simulated prices. To trade: analyse, call "
    "propose_trade with a stop loss, show the trader the proposal and checklist, and "
    "call confirm_trade only after they explicitly agree. VoltexAI is technology and "
    "education, not investment advice; never promise profits."
)


def tool_specs() -> list[dict]:
    return [t for t in copilot_tools.TOOLS if t["name"] not in _UI_ONLY] + _EXTRA_TOOLS


server: Server = Server("voltexai", version=settings.APP_VERSION, instructions=INSTRUCTIONS)


@server.list_tools()
async def _list_tools() -> list[types.Tool]:
    return [types.Tool(name=t["name"], description=t["description"], inputSchema=t["input_schema"])
            for t in tool_specs()]


class ToolFailed(Exception):
    """Raised so the MCP SDK returns the message as an isError result."""


def _user_id_from_request() -> int:
    req = server.request_context.request
    uid = getattr(getattr(req, "state", None), "vx_user_id", None) if req is not None else None
    if not uid:
        raise ToolFailed("Not authenticated.")
    return int(uid)


async def _call(name: str, args: dict, user_id: int) -> dict:
    from ..models import User
    from ..routes import copilot_routes

    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        if not user:
            raise ToolFailed("Account not found.")

        if name == "list_trade_proposals":
            rows = (db.query(TradeProposal)
                      .filter(TradeProposal.user_id == user.id, TradeProposal.status == "pending")
                      .order_by(TradeProposal.created_at.desc()).limit(20).all())
            return {"proposals": [copilot_tools.proposal_dict(p) for p in rows]}

        if name in ("confirm_trade", "reject_trade"):
            problems = copilot_tools.validate(
                next(t for t in _EXTRA_TOOLS if t["name"] == name)["input_schema"], args)
            if problems:
                raise ToolFailed("; ".join(problems))
            pid = args["proposal_id"]
            try:
                if name == "reject_trade":
                    return copilot_routes.reject(pid, user=user, db=db)
                if getattr(get_broker(), "is_live", False) and not settings.HOSTED_MCP_ALLOW_LIVE:
                    raise ToolFailed("This server trades a live-money account, and live "
                                     "execution through MCP is turned off. Confirm the "
                                     "proposal in the VoltexAI Copilot instead.")
                return await copilot_routes.confirm(pid, user=user, db=db)
            except HTTPException as e:
                raise ToolFailed(str(e.detail)) from e

        result, is_error = await copilot_tools.run_tool(name, args, ToolContext(db=db, user=user))
        if is_error:
            raise ToolFailed(json.dumps(result, default=str)[:2000])
        return result
    finally:
        db.close()


@server.call_tool()
async def _call_tool(name: str, arguments: dict[str, Any]) -> dict:
    if name not in {t["name"] for t in tool_specs()}:
        raise ToolFailed(f"Unknown tool '{name}'.")
    result = await _call(name, arguments or {}, _user_id_from_request())
    # structured content must be a JSON object; round-trip through JSON to drop
    # values (datetimes, Decimals) the protocol can't carry
    return json.loads(json.dumps(result, default=str))


_manager: StreamableHTTPSessionManager | None = None


@asynccontextmanager
async def running():
    """Run the MCP session manager for one app lifespan (a manager runs only once)."""
    global _manager
    previous = _manager                  # restore on exit: lifespans can nest (tests)
    mgr = StreamableHTTPSessionManager(app=server, json_response=True, stateless=True)
    async with mgr.run():
        _manager = mgr
        try:
            yield
        finally:
            _manager = previous


class McpEndpoint:
    """ASGI endpoint for /mcp: checks the bearer token, then hands off to MCP."""

    async def __call__(self, scope, receive, send) -> None:
        if not settings.HOSTED_MCP_ENABLED:
            await JSONResponse({"detail": "MCP is turned off on this server."},
                               status_code=404)(scope, receive, send)
            return
        headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        auth = headers.get("authorization", "")
        token = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
        db = SessionLocal()
        try:
            user = mcp_tokens.user_for(db, token)
            uid = user.id if user else None
        finally:
            db.close()
        if not uid:
            await JSONResponse(
                {"detail": "Missing or invalid token. Create one on your VoltexAI Account "
                           "page and send it as 'Authorization: Bearer <token>'."},
                status_code=401, headers={"WWW-Authenticate": "Bearer"})(scope, receive, send)
            return
        if _manager is None:
            await JSONResponse({"detail": "MCP is starting up; try again."},
                               status_code=503)(scope, receive, send)
            return
        scope.setdefault("state", {})["vx_user_id"] = uid
        await _manager.handle_request(scope, receive, send)
