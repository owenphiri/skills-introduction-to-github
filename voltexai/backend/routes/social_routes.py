"""
Voltex social routes (public).
GET /api/social/testimonials   - Success Stories content + real platform stats
GET /api/social/proof          - real recent activity for the bottom-left toasts

Every number and event here comes from the database (services/platform_stats).
The feed is empty when nothing has happened yet; it is never padded.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..data.social import TESTIMONIALS
from ..services import platform_stats

router = APIRouter(prefix="/api/social", tags=["social"])


@router.get("/testimonials")
def testimonials(db: Session = Depends(get_db)):
    return {"testimonials": TESTIMONIALS, "stats": platform_stats.highlights(db)}


@router.get("/proof")
def proof(db: Session = Depends(get_db)):
    events = platform_stats.recent_activity(db, limit=20)
    return {"count": len(events), "events": events,
            "note": "Real activity from the last 14 days. Traders are never named."}
