#!/usr/bin/env python3
"""
Run every active EA Fleet deployment once — schedule it to keep the fleet live.

    cd voltexai && python -m scripts.run_fleet

Run it at least as often as the shortest timeframe you deploy (every 5 minutes
covers M15 and slower). Each run only acts on bars that closed since the last
one, so running more often than needed is harmless. Exits non-zero if any
deployment errored, so a scheduler can alert.
"""
import asyncio
import sys


def main() -> int:
    from backend.database import SessionLocal, init_db
    from backend.services import fleet_service

    init_db()
    db = SessionLocal()
    try:
        res = asyncio.run(fleet_service.run_cycle(db))
    finally:
        db.close()
    errors = [r for r in res["results"] if r.get("error")]
    acted = [r for r in res["results"] if r.get("actions")]
    print(f"[fleet] deployments={res['ran']} acted={len(acted)} errors={len(errors)}")
    for r in acted:
        print(f"  #{r['id']}: {'; '.join(r['actions'])}")
    for r in errors:
        print(f"  #{r['id']} ERROR: {r['error']}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
