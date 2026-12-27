"""Operational commands.

    python -m app.tasks doctor       # verify every integration really works
    python -m app.tasks reminders    # email follow-up reminders that are due
    python -m app.tasks demo-reset   # rewrite the sample account's data now

The scheduled digest and reminder jobs belonged to the application-tracker
version of this product and were removed with it.
"""

from __future__ import annotations

import sys


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    command = args[0] if args else "doctor"
    if command == "doctor":
        from app import doctor

        return doctor.run()
    if command == "reminders":
        from app.services.notifications import send_upcoming_reminders

        count = send_upcoming_reminders()
        print(f"Sent {count} reminder email(s).")
        return 0

    if command == "demo-reset":
        from app.db import SessionLocal
        from app.services.demo import ensure_demo_user

        with SessionLocal() as db:
            ensure_demo_user(db, force=True)
        print("Sample account data rewritten.")
        return 0

    print(
        f"Unknown task: {command}. Expected: doctor, reminders or demo-reset", file=sys.stderr
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
