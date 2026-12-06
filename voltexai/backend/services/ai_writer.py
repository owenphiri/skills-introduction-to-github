"""
Short, factual prose from Claude for reports and emails (fleet daily review,
weekly digest intro).

Code computes every number; Claude only explains them. Each caller passes a
JSON block of facts, and the system prompt forbids inventing figures, making
forecasts or promising profit. Returns None when no API key is set or the call
fails, so every caller has a plain template to fall back on.
"""
from __future__ import annotations

import json
import logging

import anthropic

from ..config import settings

logger = logging.getLogger(__name__)

FALLBACK_BETA = "server-side-fallback-2026-07-01"

RULES = """You write short, plain-English notes for traders using VoltexAI.

Rules:
- Use only the facts in the JSON you are given. Never invent a number, trade, \
price, date or result; if something isn't in the facts, don't mention it.
- Describe what happened and what the risk flags mean. Don't forecast markets, \
recommend trades, or promise or imply future profit.
- Losses are stated as plainly as wins.
- If a fact says prices were simulated, say so.
- Plain text only: short paragraphs, no headings, no markdown, no emojis.
- Stay under the word limit you are given."""

_client: anthropic.Anthropic | None = None


def configured() -> bool:
    return bool(settings.ANTHROPIC_API_KEY)


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY or None)
    return _client


def write(task: str, facts: dict, max_words: int = 180) -> str | None:
    """Claude's text for `task` from `facts`, or None if unavailable."""
    if not configured():
        return None
    params = dict(
        model=settings.CLAUDE_MODEL,
        max_tokens=4000,
        system=[{"type": "text", "text": RULES, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content":
                   f"{task}\nWord limit: {max_words}.\n\nFacts (JSON):\n"
                   f"{json.dumps(facts, default=str, indent=1)}"}],
        output_config={"effort": settings.AI_WRITER_EFFORT},
    )
    client = _get_client()
    try:
        if settings.COPILOT_FALLBACKS:
            resp = client.beta.messages.create(**params, betas=[FALLBACK_BETA],
                                               fallbacks="default")
        else:
            resp = client.messages.create(**params)
    except anthropic.APIError as e:
        logger.warning("AI writer call failed: %s", e)
        return None
    if resp.stop_reason == "refusal":
        logger.warning("AI writer declined: %s", getattr(resp, "stop_details", None))
        return None
    text = "\n\n".join(b.text.strip() for b in resp.content if b.type == "text").strip()
    return text or None
