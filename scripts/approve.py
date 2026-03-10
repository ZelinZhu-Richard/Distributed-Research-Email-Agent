"""Draft review and approval CLI.

Lists pending_review outreach drafts and allows the operator to approve
or reject them interactively before the SMTP sender picks them up.

Usage:
    python -m scripts.approve              # list pending drafts
    python -m scripts.approve --approve-all  # approve everything
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from src.config import settings
from src.db.pool import DatabasePool
from src.db.schema import SchemaManager
from src.logging_config import setup_logging

logger = logging.getLogger(__name__)


async def list_drafts(db: DatabasePool) -> list[dict]:
    """Return all outreach records in ``pending_review`` status."""
    rows = await db.fetch(
        """
        SELECT o.id,
               o.evaluation_score,
               o.email_subject,
               o.email_body,
               o.reference_paper,
               o.evaluation_reasoning,
               p.full_name,
               p.email,
               p.department,
               u.name AS university_name
        FROM   outreach_records o
        JOIN   professors p ON p.id = o.professor_id
        JOIN   universities u ON u.id = p.university_id
        WHERE  o.status = 'pending_review'
        ORDER  BY o.evaluation_score DESC, o.created_at ASC;
        """
    )
    return [dict(r) for r in rows]


async def approve_record(db: DatabasePool, outreach_id: str) -> None:
    """Transition a single outreach record to ``approved``."""
    await db.execute(
        "UPDATE outreach_records SET status = 'approved'::outreach_status WHERE id = $1;",
        outreach_id,
    )


async def reject_record(db: DatabasePool, outreach_id: str) -> None:
    """Transition a single outreach record to ``opted_out``."""
    await db.execute(
        "UPDATE outreach_records SET status = 'opted_out'::outreach_status WHERE id = $1;",
        outreach_id,
    )


def _print_draft(idx: int, d: dict) -> None:
    """Pretty-print a single draft."""
    print(f"\n{'='*72}")
    print(f"  [{idx}]  {d['full_name']}  —  {d['university_name']}")
    print(f"        Dept: {d.get('department', 'N/A')}  |  Email: {d.get('email', 'N/A')}")
    print(f"        Score: {d['evaluation_score']}/10")
    print(f"        Ref:   {d.get('reference_paper', 'N/A')}")
    print(f"  {'─'*68}")
    print(f"  Subject: {d['email_subject']}")
    print(f"  {'─'*68}")
    print(f"  {d['email_body']}")
    print(f"{'='*72}")


async def interactive_review(db: DatabasePool) -> None:
    """Walk through each draft and prompt for approval."""
    drafts = await list_drafts(db)

    if not drafts:
        print("\nNo drafts pending review.")
        return

    print(f"\n{len(drafts)} draft(s) pending review.\n")

    for idx, draft in enumerate(drafts, 1):
        _print_draft(idx, draft)
        while True:
            choice = input("\n  [a]pprove / [r]eject / [s]kip / [q]uit > ").strip().lower()
            if choice in ("a", "approve"):
                await approve_record(db, draft["id"])
                print("  → Approved.")
                break
            elif choice in ("r", "reject"):
                await reject_record(db, draft["id"])
                print("  → Rejected.")
                break
            elif choice in ("s", "skip"):
                print("  → Skipped.")
                break
            elif choice in ("q", "quit"):
                print("  Exiting review.")
                return
            else:
                print("  Invalid choice. Use a/r/s/q.")


async def approve_all(db: DatabasePool) -> None:
    """Approve every pending draft without prompting."""
    drafts = await list_drafts(db)
    if not drafts:
        print("No drafts pending review.")
        return

    for draft in drafts:
        await approve_record(db, draft["id"])

    print(f"Approved {len(drafts)} draft(s).")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Review and approve outreach drafts.")
    parser.add_argument("--approve-all", action="store_true", help="Approve all pending drafts.")
    args = parser.parse_args()

    setup_logging()

    async with DatabasePool() as db:
        schema = SchemaManager(db.pool)
        await schema.apply()

        if args.approve_all:
            await approve_all(db)
        else:
            await interactive_review(db)


if __name__ == "__main__":
    asyncio.run(main())
