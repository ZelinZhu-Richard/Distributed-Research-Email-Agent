"""Async SMTP relay for approved outreach emails.

Reads outreach records with status ``approved`` from the database, sends
them via ``aiosmtplib``, and transitions their status to ``email_sent``.

A ``dry_run`` toggle (default: True) prints the email to the log instead
of hitting the network, so drafts can be reviewed safely.
"""

from __future__ import annotations

import asyncio
import logging
from email.message import EmailMessage
from typing import Any
from uuid import UUID

import aiosmtplib

from src.config import settings
from src.db.pool import DatabasePool
from src.logging_config import new_trace_id

logger = logging.getLogger(__name__)


class EmailSender:
    """Async SMTP relay with dry-run support.

    Usage::

        sender = EmailSender(db)
        sent = await sender.send_approved()          # dry-run by default
        sent = await sender.send_approved(dry_run=False)  # live send
    """

    def __init__(self, db: DatabasePool) -> None:
        self._db = db

    async def send_approved(self, dry_run: bool | None = None) -> int:
        """Send all approved outreach emails.

        Parameters
        ----------
        dry_run:
            If True, log emails instead of sending.  Defaults to the
            ``RA_SMTP_DRY_RUN`` setting if not provided.

        Returns
        -------
        int
            Number of emails processed.
        """
        if dry_run is None:
            dry_run = settings.smtp_dry_run

        trace_id = new_trace_id()
        records = await self._fetch_approved()

        if not records:
            logger.debug("No approved emails to send.")
            return 0

        logger.info(
            "Sending approved emails",
            extra={"count": len(records), "dry_run": dry_run, "trace_id": trace_id},
        )

        sent_count = 0
        for record in records:
            success = await self._send_one(record, dry_run=dry_run)
            if success:
                sent_count += 1

        logger.info(
            "Email send cycle complete",
            extra={"sent": sent_count, "total": len(records), "dry_run": dry_run},
        )
        return sent_count

    # ── Internals ─────────────────────────────────────────────────────────

    async def _send_one(self, record: dict[str, Any], *, dry_run: bool) -> bool:
        """Send (or dry-run) a single email and update the database."""
        outreach_id: UUID = record["id"]
        to_addr: str | None = record["email"]
        subject: str = record["email_subject"]
        body: str = record["email_body"]
        professor_name: str = record["full_name"]

        if not to_addr:
            logger.warning(
                "No email address for professor; skipping",
                extra={"professor": professor_name, "outreach_id": str(outreach_id)},
            )
            return False

        msg = EmailMessage()
        msg["From"] = f"{settings.user_full_name} <{settings.user_email}>"
        msg["To"] = to_addr
        msg["Subject"] = subject
        msg.set_content(body)

        if dry_run:
            logger.info(
                "DRY RUN — email not sent",
                extra={
                    "to": to_addr,
                    "subject": subject,
                    "professor": professor_name,
                    "body_preview": body[:300],
                },
            )
            # In dry-run mode, do NOT update the status so the email
            # stays in the queue for a real send later.
            return True

        try:
            await aiosmtplib.send(
                msg,
                hostname=settings.smtp_host,
                port=settings.smtp_port,
                username=settings.smtp_user or None,
                password=settings.smtp_password or None,
                start_tls=settings.smtp_use_tls,
            )
            logger.info(
                "Email sent",
                extra={"to": to_addr, "subject": subject, "professor": professor_name},
            )
        except (aiosmtplib.SMTPException, OSError) as exc:
            logger.error(
                "SMTP send failed",
                extra={
                    "to": to_addr,
                    "professor": professor_name,
                    "error": str(exc),
                },
            )
            await self._mark_bounced(outreach_id, str(exc))
            return False

        await self._mark_sent(outreach_id)
        return True

    # ── Database helpers ──────────────────────────────────────────────────

    async def _fetch_approved(self) -> list[dict[str, Any]]:
        """Return all outreach records with status 'approved'."""
        query = """
            SELECT o.id,
                   o.email_subject,
                   o.email_body,
                   p.full_name,
                   p.email
            FROM   outreach_records o
            JOIN   professors p ON p.id = o.professor_id
            WHERE  o.status = 'approved'
            ORDER  BY o.created_at ASC;
        """
        rows = await self._db.fetch(query)
        return [dict(row) for row in rows]

    async def _mark_sent(self, outreach_id: UUID) -> None:
        """Transition an outreach record to ``email_sent``."""
        await self._db.execute(
            """
            UPDATE outreach_records
            SET    status  = 'email_sent'::outreach_status,
                   sent_at = NOW()
            WHERE  id = $1;
            """,
            outreach_id,
        )

    async def _mark_bounced(self, outreach_id: UUID, error: str) -> None:
        """Transition an outreach record to ``bounced``."""
        await self._db.execute(
            """
            UPDATE outreach_records
            SET    status     = 'bounced'::outreach_status,
                   last_error = $2
            WHERE  id = $1;
            """,
            outreach_id,
        )
