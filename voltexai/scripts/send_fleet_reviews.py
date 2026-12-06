#!/usr/bin/env python3
"""
Email each trader their daily EA Fleet review — cron-friendly.

For every user with an active or paused deployment, builds the review from the
last 24 hours (numbers and risk flags computed in code, explained by Claude
when ANTHROPIC_API_KEY is set, a plain summary otherwise) and emails it when
something happened: a trade closed or a risk flag was raised. Quiet days send
nothing. Schedule it once a day, e.g. a Render cron at 18:00 UTC:

    cd voltexai && python -m scripts.send_fleet_reviews

Delivery depends on EMAIL_PROVIDER (console only logs). Exits non-zero if any
send failed so a scheduler can alert.
"""
import html
import sys


def main() -> int:
    from backend.config import settings
    from backend.database import SessionLocal, init_db
    from backend.models import EADeployment, User
    from backend.services import email_service, fleet_review, mailing

    init_db()
    db = SessionLocal()
    sent = failed = skipped = 0
    try:
        user_ids = {d.user_id for d in db.query(EADeployment)
                    .filter(EADeployment.status.in_(["active", "paused"])).all()}
        for uid in sorted(user_ids):
            user = db.get(User, uid)
            if not user or not user.email or not getattr(user, "is_active", True):
                continue
            r = fleet_review.review(db, user)
            f = r["facts"]
            if not f["totals"]["trades"] and not f["risk_flags"]:
                skipped += 1
                continue
            t = f["totals"]
            subject = (f"Your EA Fleet today: {t['trades']} trade(s), {t['net_r']:+.2f}R"
                       if t["trades"] else "Your EA Fleet today: action needed")
            body = "".join(f"<p>{html.escape(p.strip())}</p>"
                           for p in r["report"].split("\n\n") if p.strip())
            body += ('<p style="color:#8b97ac;font-size:12px">Numbers are from your fleet '
                     'records; the summary is written by AI from those numbers. Trading is '
                     'high-risk and past results do not guarantee future results. You get '
                     'this because you have EA deployments; pause or close them on the EA '
                     'Fleet page to stop.</p>')
            page = email_service._wrap("Your daily EA Fleet review", body,
                                       "Open EA Fleet", f"{settings.FRONTEND_URL}/eas")
            ok = mailing._send_tracked(db, user.email, subject, page, r["report"], "fleet_review")
            sent += ok
            failed += not ok
        print(f"[fleet-reviews] provider={settings.EMAIL_PROVIDER} users={len(user_ids)} "
              f"sent={sent} failed={failed} quiet={skipped}")
        return 1 if failed else 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
