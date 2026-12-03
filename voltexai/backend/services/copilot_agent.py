"""
VoltexAI AI Copilot — Claude with trading tools, streamed to the browser.

A manual agentic loop on the Messages API: each turn streams Claude's text (and a
summary of its reasoning), runs the tools it asks for against the signed-in
trader's context, and pushes UI events (chart directives, trade proposals) over
the same Server-Sent-Events channel. The loop is written by hand rather than
with the SDK tool runner because every tool call must surface in the UI as it
happens and run with this request's database session and user.

Events yielded (dicts; the route serialises them as SSE):
  {"type": "delta", "text": ...}            assistant text
  {"type": "thinking", "text": ...}         reasoning summary
  {"type": "tool_start", "id", "name", "input"}
  {"type": "tool_result", "id", "name", "ok", "summary"}
  {"type": "chart", "symbol", "timeframe", "levels"}
  {"type": "proposal", "proposal": {...}}
  {"type": "error", "message": ...}
  {"type": "done", "tokens_in", "tokens_out", "model", "data_sources", "text"}
"""
from __future__ import annotations

import json
import logging
from typing import AsyncGenerator

import anthropic
from anthropic import AsyncAnthropic

from ..config import settings
from . import copilot_tools
from .copilot_tools import ToolContext

logger = logging.getLogger(__name__)

FALLBACK_BETA = "server-side-fallback-2026-07-01"
MAX_TOOL_RESULT_CHARS = 12_000
MAX_JSON_RETRIES = 2

SYSTEM_PROMPT = """You are the VoltexAI Copilot, a trading analyst built into the VoltexAI \
platform for retail traders, many of them in Africa. You have live tools for market data, \
the VoltexAI quant engine, chart patterns, multi-timeframe top-down analysis, ICT liquidity, \
sentiment, the economic calendar, the trader's own account, position sizing, the trader's \
chart, and trade proposals.

How you work:
- Every price, level, grade or statistic you state must come from a tool result in this \
conversation. If you have not looked something up, look it up or say you do not know.
- Each analysis result carries data_source. If it is "synthetic", say plainly that the \
levels come from the simulated feed and are illustrative, not tradable.
- For "should I trade X" or "analyse X", start with top_down_analysis, then add \
chart_pattern, liquidity_assessment or technical_signal where they would change the \
answer. Check economic_calendar when news could matter.
- When you discuss specific levels, call show_on_chart so the trader sees them on their \
chart.
- Respect the top-down verdict: when it says WAIT, explain what would turn it into a \
trade instead of forcing one.
- Only call propose_trade when the evidence supports the trade and the trader wants to act \
on it. Use 1% risk unless the trader asks for something else. A proposal is not an order: \
tell the trader to review the card and press Confirm, and that they can reject it.
- Size positions with calculate_position_size; never guess quantities.

Style: lead with the verdict, then the evidence, then the plan with exact levels. Keep \
replies short and scannable; use small tables for levels. Be direct about risk.

VoltexAI provides technology and education, not personalised investment advice. Never \
promise or imply profits; trading leveraged products can lose money quickly."""

_client: AsyncAnthropic | None = None


def _get_client() -> AsyncAnthropic:
    global _client
    if _client is None:
        _client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY or None)
    return _client


def ai_configured() -> bool:
    return bool(settings.ANTHROPIC_API_KEY)


def _summarize(name: str, r: dict) -> str:
    """One-line description of a tool result for the UI chip."""
    if not isinstance(r, dict):
        return "done"
    if r.get("error"):
        return str(r["error"])[:160]
    if r.get("INVALID_INPUT") or r.get("INVALID_JSON"):
        return "invalid input — Claude will retry"
    src = f" · {r['data_source']}" if r.get("data_source") else ""
    if name == "top_down_analysis":
        return f"{r.get('verdict')} · grade {r.get('grade')}{src}"
    if name == "technical_signal":
        return f"{r.get('direction')} · grade {r.get('grade')}{src}"
    if name == "chart_pattern":
        return f"{(r.get('pattern') or {}).get('name', 'no pattern')}{src}"
    if name == "pattern_confluence":
        return f"{r.get('label')} · {r.get('agreement')}% agree{src}"
    if name == "liquidity_assessment":
        return f"{r.get('stance', 'mapped')}{src}"
    if name == "scan_setups":
        return f"{r.get('count', 0)} setup(s) on {r.get('timeframe')}{src}"
    if name == "get_market_snapshot":
        return ", ".join(f"{q['symbol']} {q['price']}" for q in r.get("quotes", [])[:4])
    if name == "get_account":
        return f"{r.get('account_mode')} · equity {r.get('equity')}"
    if name == "get_open_positions":
        return f"{len(r.get('positions', []))} open position(s)"
    if name == "calculate_position_size":
        return f"{r.get('units')} units · ${r.get('risk_amount_usd')} at risk"
    if name == "show_on_chart":
        return f"chart → {r.get('symbol')} {r.get('timeframe')}"
    if name == "propose_trade":
        if r.get("rejected"):
            return "blocked: " + "; ".join(r.get("reasons", []))
        return f"proposal #{r.get('proposal_id')} awaiting your confirmation"
    if name == "economic_calendar":
        return f"{len(r.get('events', []))} event(s)"
    return "done"


def _result_content(result: dict) -> str:
    text = json.dumps(result, default=str, separators=(",", ":"))
    if len(text) > MAX_TOOL_RESULT_CHARS:
        text = text[:MAX_TOOL_RESULT_CHARS] + '..."[truncated]"'
    return text


def _request_params(messages: list) -> dict:
    params = dict(
        model=settings.CLAUDE_MODEL,
        max_tokens=settings.CLAUDE_MAX_TOKENS,
        system=[{"type": "text", "text": SYSTEM_PROMPT,
                 "cache_control": {"type": "ephemeral"}}],
        tools=copilot_tools.api_tools(),
        messages=messages,
        thinking={"type": "adaptive", "display": "summarized"},
        output_config={"effort": settings.COPILOT_EFFORT},
    )
    if settings.COPILOT_FALLBACKS:
        params.update(betas=[FALLBACK_BETA], fallbacks="default")
    return params


async def run(ctx: ToolContext, history: list[dict],
              user_message: str) -> AsyncGenerator[dict, None]:
    """Drive one user turn to completion, yielding UI events."""
    if not ai_configured():
        yield {"type": "error",
               "message": "The AI Copilot is not configured on this server "
                          "(ANTHROPIC_API_KEY is missing)."}
        return

    client = _get_client()
    pending: list[dict] = []
    ctx.emit = pending.append
    messages: list = [{"role": m["role"], "content": m["content"]} for m in history]
    messages.append({"role": "user", "content": user_message})
    tokens_in = tokens_out = 0
    texts: list[str] = []
    model_used = settings.CLAUDE_MODEL

    for _round in range(settings.COPILOT_MAX_TOOL_ROUNDS):
        final = None
        for attempt in range(MAX_JSON_RETRIES + 1):
            turn_text: list[str] = []
            try:
                stream_cm = (client.beta.messages.stream(**_request_params(messages))
                             if settings.COPILOT_FALLBACKS
                             else client.messages.stream(**_request_params(messages)))
                async with stream_cm as stream:
                    async for event in stream:
                        if event.type == "text":
                            turn_text.append(event.text)
                            yield {"type": "delta", "text": event.text}
                        elif event.type == "thinking" and event.thinking:
                            yield {"type": "thinking", "text": event.thinking}
                        elif (event.type == "content_block_start"
                              and getattr(event.content_block, "type", "") == "tool_use"):
                            yield {"type": "tool_pending", "name": event.content_block.name}
                    final = await stream.get_final_message()
                break
            except ValueError as e:
                # An eagerly streamed tool input the SDK could not parse at all:
                # there is no tool_use_id to answer, so re-issue the request.
                logger.warning("Copilot: unparseable tool input (%s), retry %d", e, attempt + 1)
                if attempt == MAX_JSON_RETRIES:
                    yield {"type": "error", "message": "The model produced malformed tool input "
                                                       "repeatedly. Please rephrase and retry."}
                    return
            except anthropic.AuthenticationError:
                yield {"type": "error", "message": "AI authentication failed — check the "
                                                   "server's ANTHROPIC_API_KEY."}
                return
            except anthropic.RateLimitError:
                yield {"type": "error", "message": "The AI service is rate-limited. "
                                                   "Try again in a minute."}
                return
            except anthropic.APIStatusError as e:
                logger.error("Copilot API error %s: %s", e.status_code, e)
                yield {"type": "error", "message": f"AI service error ({e.status_code})."}
                return
            except anthropic.APIConnectionError:
                yield {"type": "error", "message": "Could not reach the AI service."}
                return

        tokens_in += getattr(final.usage, "input_tokens", 0) or 0
        tokens_out += getattr(final.usage, "output_tokens", 0) or 0
        model_used = getattr(final, "model", model_used) or model_used
        if turn_text:
            texts.append("".join(turn_text))

        if final.stop_reason == "refusal":
            yield {"type": "error",
                   "message": "The model declined this request. Try rephrasing it."}
            break

        tool_uses = [b for b in final.content if getattr(b, "type", "") == "tool_use"]
        if final.stop_reason == "max_tokens" and tool_uses:
            yield {"type": "error", "message": "The reply was cut off before a tool call "
                                               "finished; ask a narrower question."}
            break

        # Append the full assistant content (thinking, text, tool_use, fallback blocks)
        messages.append({"role": "assistant", "content": final.content})
        if not tool_uses:
            break

        results = []
        for block in tool_uses:
            yield {"type": "tool_start", "id": block.id, "name": block.name,
                   "input": block.input}
            result, is_error = await copilot_tools.run_tool(block.name, block.input, ctx)
            while pending:
                yield pending.pop(0)
            yield {"type": "tool_result", "id": block.id, "name": block.name,
                   "ok": not is_error, "summary": _summarize(block.name, result)}
            entry = {"type": "tool_result", "tool_use_id": block.id,
                     "content": _result_content(result)}
            if is_error:
                entry["is_error"] = True
            results.append(entry)
        messages.append({"role": "user", "content": results})
    else:
        yield {"type": "error", "message": "Reached the tool-call limit for one question; "
                                           "showing what was found so far."}

    yield {"type": "done", "tokens_in": tokens_in, "tokens_out": tokens_out,
           "model": model_used, "data_sources": sorted(ctx.data_sources),
           "text": "\n\n".join(t for t in texts if t.strip())}
