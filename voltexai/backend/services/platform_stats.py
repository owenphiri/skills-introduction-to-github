"""
Real platform numbers for every public counter: sign-ups, countries, recent
activity and the VIP signal record. Everything here is counted from the
database; nothing is seeded, extrapolated or padded.

Activity items never name a user: a sign-up shows only its country, so the
public feed can't be used to identify anyone.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..data.competitions import get_contest
from ..models import User, ProSignal, ProSignalEvent, ContestEntry, Order, OrderStatus

_CACHE: dict = {"at": 0.0, "data": None}
_TTL_S = 60

# country -> (region, flag). Unlisted countries count under "Rest of world".
_REGION_OF = {
    **{c: ("Southern Africa", "🌍") for c in (
        "Zambia", "South Africa", "Zimbabwe", "Botswana", "Namibia", "Malawi",
        "Mozambique", "Lesotho", "Eswatini", "Angola")},
    **{c: ("East Africa", "🌍") for c in (
        "Kenya", "Tanzania", "Uganda", "Rwanda", "Ethiopia", "Burundi", "Somalia",
        "South Sudan")},
    **{c: ("West Africa", "🌍") for c in (
        "Nigeria", "Ghana", "Senegal", "Ivory Coast", "Côte D'Ivoire", "Cameroon",
        "Sierra Leone", "Liberia", "Gambia", "Mali", "Benin", "Togo", "Burkina Faso")},
    **{c: ("North Africa", "🌍") for c in ("Egypt", "Morocco", "Tunisia", "Algeria", "Libya")},
    **{c: ("Middle East", "🌏") for c in (
        "Uae", "United Arab Emirates", "Saudi Arabia", "Qatar", "Kuwait", "Bahrain",
        "Oman", "Jordan")},
    **{c: ("Europe", "🌍") for c in (
        "United Kingdom", "Uk", "Portugal", "Netherlands", "Germany", "France", "Spain",
        "Italy", "Ireland", "Belgium", "Sweden", "Norway", "Poland")},
    **{c: ("North America", "🌎") for c in ("Canada", "United States", "Usa", "Mexico")},
}


def _country(raw: str | None) -> str | None:
    c = (raw or "").strip()
    return c.title() if c else None


def _ago_s(ts: datetime | None, now: datetime) -> int:
    return max(0, int((now - ts).total_seconds())) if ts else 0


def compute(db: Session) -> dict:
    now = datetime.utcnow()
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)

    total = db.query(func.count(User.id)).scalar() or 0
    today = db.query(func.count(User.id)).filter(User.created_at >= day0).scalar() or 0
    week = (db.query(func.count(User.id))
              .filter(User.created_at >= now - timedelta(days=7)).scalar() or 0)

    by_country: dict[str, int] = {}
    for raw, n in db.query(User.country, func.count(User.id)).group_by(User.country).all():
        c = _country(raw)
        if c:
            by_country[c] = by_country.get(c, 0) + n
    regions: dict[str, dict] = {}
    for c, n in by_country.items():
        name, flag = _REGION_OF.get(c, ("Rest of world", "🌐"))
        r = regions.setdefault(name, {"name": name, "flag": flag, "count": 0})
        r["count"] += n

    graded = (db.query(ProSignal)
                .filter(ProSignal.status.in_(["closed", "cancelled"]),
                        ProSignal.result_r.isnot(None)).all())
    wins = sum(1 for s in graded if s.result_r > 0)

    filled = (db.query(func.count(Order.id))
                .filter(Order.status == OrderStatus.FILLED).scalar() or 0)

    return {
        "users": total,
        "users_today": today,
        "users_7d": week,
        "countries": len(by_country),
        "regions": sorted(regions.values(), key=lambda r: -r["count"]),
        "signals_closed": len(graded),
        "signal_win_rate": round(wins / len(graded) * 100, 1) if graded else None,
        "signal_total_r": round(sum(s.result_r for s in graded), 2) if graded else None,
        "orders_filled": filled,
        "as_of": now.isoformat() + "Z",
    }


def snapshot(db: Session) -> dict:
    """Cached for a minute so public pages don't count the tables on every view."""
    if _CACHE["data"] is None or time.time() - _CACHE["at"] > _TTL_S:
        _CACHE["data"] = compute(db)
        _CACHE["at"] = time.time()
    return _CACHE["data"]


def recent_activity(db: Session, limit: int = 20, days: int = 14) -> list[dict]:
    """Real recent events, newest first. Empty if nothing happened."""
    now = datetime.utcnow()
    since = now - timedelta(days=days)
    out: list[dict] = []

    for u in (db.query(User).filter(User.created_at >= since)
                .order_by(User.created_at.desc()).limit(limit).all()):
        c = _country(u.country)
        out.append({"type": "signup", "title": "New trader joined",
                    "detail": f"from {c}" if c else "Welcome to VoltexAI",
                    "country": c, "ago_s": _ago_s(u.created_at, now)})

    for e in (db.query(ContestEntry).filter(ContestEntry.joined_at >= since)
                .order_by(ContestEntry.joined_at.desc()).limit(limit).all()):
        contest = get_contest(e.contest_id)
        if contest:
            out.append({"type": "leaderboard", "title": "Competition entry",
                        "detail": f"A trader entered the {contest['name']}",
                        "ago_s": _ago_s(e.joined_at, now)})

    # closed VIP signals, timed by their closing event
    closes = (db.query(ProSignalEvent, ProSignal)
                .join(ProSignal, ProSignal.id == ProSignalEvent.signal_id)
                .filter(ProSignalEvent.event.in_(["closed", "cancelled", "sl"]),
                        ProSignalEvent.created_at >= since, ProSignal.result_r.isnot(None))
                .order_by(ProSignalEvent.created_at.desc()).limit(limit).all())
    seen: set[int] = set()
    for ev, sig in closes:
        if sig.id in seen:
            continue
        seen.add(sig.id)
        r = sig.result_r
        out.append({"type": "signal", "title": f"{sig.symbol} {sig.direction.upper()} signal closed",
                    "detail": f"Result {'+' if r >= 0 else ''}{round(r, 2)}R",
                    "win": r > 0, "ago_s": _ago_s(ev.created_at, now)})

    out.sort(key=lambda x: x["ago_s"])
    return out[:limit]


def highlights(db: Session) -> list[dict]:
    """Stat tiles for the Success Stories page and the dashboard."""
    s = snapshot(db)
    return [
        {"value": f"{s['users']:,}", "label": "Registered traders"},
        {"value": str(s["countries"]), "label": "Countries"},
        {"value": f"{s['signals_closed']:,}", "label": "VIP signals closed"},
        {"value": f"{s['signal_win_rate']}%" if s["signal_win_rate"] is not None else "—",
         "label": "Signal win rate"},
    ]


def live_counter(db: Session) -> dict:
    """The live trader counter: real sign-ups, grouped by region."""
    s = snapshot(db)
    recent = [{"country": e["country"], "ago_s": e["ago_s"]}
              for e in recent_activity(db, limit=6) if e["type"] == "signup"]
    return {"total": s["users"], "today": s["users_today"], "week": s["users_7d"],
            "countries": s["countries"], "regions": s["regions"], "recent": recent,
            "stats": s}
