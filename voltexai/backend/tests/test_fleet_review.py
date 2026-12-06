"""Daily fleet review (engine numbers, Claude prose), the AI writer and the emails."""
import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from backend.database import SessionLocal
from backend.models import EADeployment, EAFleetTrade, User
from backend.services import ai_writer, fleet_review


class FakeMessages:
    def __init__(self, text="Fleet summary from Claude.", stop="end_turn"):
        self.calls, self.text, self.stop = [], text, stop

    def create(self, **params):
        self.calls.append(json.loads(json.dumps(params, default=str)))
        return SimpleNamespace(stop_reason=self.stop, stop_details=None,
                               content=[SimpleNamespace(type="text", text=self.text)])


@pytest.fixture
def fake_claude(monkeypatch):
    msgs = FakeMessages()
    client = SimpleNamespace(messages=msgs, beta=SimpleNamespace(messages=msgs))
    monkeypatch.setattr(ai_writer, "_get_client", lambda: client)
    monkeypatch.setattr(ai_writer, "configured", lambda: True)
    fleet_review._CACHE.clear()
    return msgs


def _seed(user_id, pnls, active=True):
    db = SessionLocal()
    d = EADeployment(user_id=user_id, name="FX Sniper", symbol="EURUSD", timeframe="H1",
                     spec="{}", status="active" if active else "paused",
                     last_run_at=datetime.utcnow(), trades=len(pnls),
                     wins=sum(p > 0 for p in pnls), realized_pnl=sum(pnls))
    db.add(d)
    db.commit()
    for i, p in enumerate(pnls):
        db.add(EAFleetTrade(deployment_id=d.id, user_id=user_id, symbol="EURUSD", side="long",
                            units=1000, entry=1.1, exit=1.1 + p / 1000, pnl=p, r=p / 10,
                            reason="stop" if p < 0 else "target",
                            opened_at=datetime.utcnow() - timedelta(hours=3),
                            closed_at=datetime.utcnow() - timedelta(minutes=30 - i)))
    db.commit()
    db.close()


def _user(uid):
    db = SessionLocal()
    return db, db.get(User, uid)


def test_facts_compute_totals_and_flags(paid_user):
    _seed(paid_user["user_id"], [-10.0, -12.0, -11.0])
    db, user = _user(paid_user["user_id"])
    f = fleet_review.facts(db, user)
    db.close()
    assert f["totals"] == {"trades": 3, "wins": 0, "net_pnl": -33.0, "net_r": -3.3}
    assert any("last 3 fleet trades were all losses" in x for x in f["risk_flags"])
    assert any("-3.3R" in x for x in f["risk_flags"])
    assert f["deployments"][0]["market"] == "EURUSD H1"


def test_template_without_claude(paid_user, monkeypatch):
    monkeypatch.setattr(ai_writer, "configured", lambda: False)
    fleet_review._CACHE.clear()
    _seed(paid_user["user_id"], [20.0])
    db, user = _user(paid_user["user_id"])
    r = fleet_review.review(db, user)
    db.close()
    assert r["ai"] is False and "closed 1 trade" in r["report"]


def test_claude_writes_review_from_facts(paid_user, fake_claude):
    _seed(paid_user["user_id"], [15.0, -5.0])
    db, user = _user(paid_user["user_id"])
    r = fleet_review.review(db, user)
    again = fleet_review.review(db, user)                     # unchanged facts -> cached
    db.close()
    assert r["ai"] is True and r["report"] == "Fleet summary from Claude."
    assert again is r and len(fake_claude.calls) == 1
    p = fake_claude.calls[0]
    assert p["model"] == "claude-opus-5-5" and "thinking" not in p
    assert p["output_config"] == {"effort": "low"}
    assert p["fallbacks"] == "default"
    facts = json.loads(p["messages"][0]["content"].split("Facts (JSON):\n", 1)[1])
    assert facts["totals"]["trades"] == 2                    # Claude gets the computed numbers


def test_refusal_falls_back_to_template(paid_user, fake_claude):
    fake_claude.stop = "refusal"
    _seed(paid_user["user_id"], [5.0])
    db, user = _user(paid_user["user_id"])
    r = fleet_review.review(db, user)
    db.close()
    assert r["ai"] is False and "closed 1 trade" in r["report"]


def test_quota_exhausted_gives_plain_summary(paid_user, fake_claude):
    _seed(paid_user["user_id"], [5.0])
    db, user = _user(paid_user["user_id"])

    def over():
        raise HTTPException(429, "Daily AI quota reached (300). Upgrade your plan.")
    r = fleet_review.review(db, user, on_ai_call=over)
    db.close()
    assert r["ai"] is False and "quota" in r["note"] and fake_claude.calls == []


def test_review_endpoint(client, paid_user, monkeypatch):
    monkeypatch.setattr(ai_writer, "configured", lambda: False)
    fleet_review._CACHE.clear()
    _seed(paid_user["user_id"], [8.0])
    r = client.get("/api/fleet/review", headers=paid_user["headers"])
    assert r.status_code == 200
    assert r.json()["facts"]["totals"]["trades"] == 1


def test_daily_email_script_sends_only_when_something_happened(paid_user, free_user, monkeypatch):
    monkeypatch.setattr(ai_writer, "configured", lambda: False)
    fleet_review._CACHE.clear()
    _seed(paid_user["user_id"], [8.0])
    sent = []
    from backend.services import mailing
    monkeypatch.setattr(mailing, "_send_tracked",
                        lambda db, to, subj, html, text, kind: sent.append((to, subj, kind)) or True)
    from scripts import send_fleet_reviews
    assert send_fleet_reviews.main() == 0
    assert (paid_user["email"], "Your EA Fleet today: 1 trade(s), +0.80R", "fleet_review") in sent
    assert all(to != free_user["email"] for to, *_ in sent)


def test_digest_intro_uses_claude_and_escapes_html(fake_claude):
    from backend.services import mailing
    fake_claude.text = "Gold leads <b>this</b> week.\n\nEducational, not advice."
    out = mailing._digest_intro([{"symbol": "XAUUSD", "direction": "LONG", "grade": "A"}], [])
    assert out == "<p>Gold leads &lt;b&gt;this&lt;/b&gt; week.</p><p>Educational, not advice.</p>"


def test_digest_intro_default_without_key(monkeypatch):
    from backend.services import mailing
    monkeypatch.setattr(ai_writer, "configured", lambda: False)
    assert "Educational only" in mailing._digest_intro([], [])
