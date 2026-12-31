"""Putting an email in Gmail's Drafts folder, or sending it."""

from __future__ import annotations

import asyncio
import imaplib
import re
import ssl
import time
from collections.abc import Callable
from email.headerregistry import Address
from email.message import EmailMessage
from email.policy import SMTP as SMTP_POLICY
from typing import Protocol
from uuid import UUID

import aiosmtplib

from src.config import Settings
from src.errors import FatalError, MaybeSentError, NotSentError, RejectedError, RetryableError
from src.profile import Profile

_LIST_LINE = re.compile(rb'\((?P<flags>[^)]*)\) (?:"[^"]*"|NIL) (?P<name>.+)$')
_TIMEOUT_S = 30


class Mailer(Protocol):
    async def check(self) -> None: ...
    async def save_draft(self, message: EmailMessage) -> None: ...
    async def send(self, message: EmailMessage) -> None: ...


def build_message(
    *, settings: Settings, profile: Profile, contact_id: UUID, to_name: str, to_email: str | None,
    subject: str, body: str,
) -> EmailMessage:  # fmt: skip
    message = EmailMessage()
    user, _, domain = settings.gmail_address.partition("@")
    message["From"] = Address(profile.name, user, domain)
    if to_email:
        to_user, _, to_domain = to_email.rpartition("@")
        message["To"] = Address(to_name, to_user, to_domain)
    if profile.reply_to:
        message["Reply-To"] = profile.reply_to
    message["Subject"] = subject
    message["Message-ID"] = f"<outreach-{contact_id}@{domain or 'localhost'}>"
    message.set_content(f"{body.strip()}\n\n{profile.sign_off.strip()}\n")
    return message


class Gmail:
    def __init__(self, settings: Settings) -> None:
        self._s = settings

    def _credentials(self) -> tuple[str, str]:
        password = self._s.gmail_app_password.get_secret_value().replace(" ", "")
        if "@" not in self._s.gmail_address or not password:
            raise FatalError("Set RA_GMAIL_ADDRESS and RA_GMAIL_APP_PASSWORD in .env.")
        return self._s.gmail_address, password

    async def check(self) -> None:
        self._credentials()
        await asyncio.to_thread(self._with_drafts, lambda box, name: None)

    async def save_draft(self, message: EmailMessage) -> None:
        """Add a draft. Safe to repeat: an existing copy is left alone."""
        self._credentials()
        raw = message.as_bytes(policy=SMTP_POLICY)

        def append(box: imaplib.IMAP4, name: str) -> None:
            box.select(name, readonly=True)
            _, found = box.search(None, "HEADER", "Message-ID", f'"{message["Message-ID"]}"')
            if found and found[0]:
                return
            status, detail = box.append(
                name, r"(\Draft)", imaplib.Time2Internaldate(time.time()), raw
            )
            if status != "OK":
                raise RetryableError(f"Gmail wouldn't save the draft: {detail!r}")

        await asyncio.to_thread(self._with_drafts, append)

    def _connect(self) -> imaplib.IMAP4:
        return imaplib.IMAP4_SSL(
            self._s.imap_host, ssl_context=ssl.create_default_context(), timeout=_TIMEOUT_S
        )

    def _with_drafts(self, action: Callable[[imaplib.IMAP4, str], None]) -> None:
        user, password = self._credentials()
        try:
            box = self._connect()
        except OSError as exc:
            raise RetryableError(f"Couldn't reach {self._s.imap_host}: {exc}") from exc
        try:
            try:
                box.login(user, password)
            except imaplib.IMAP4.error as exc:
                raise FatalError(f"Gmail rejected the app password for {user}: {exc}") from exc
            action(box, self._drafts_folder(box))
        except (imaplib.IMAP4.error, OSError) as exc:
            raise RetryableError(f"Gmail IMAP problem: {exc}") from exc
        finally:
            try:
                box.logout()
            except (imaplib.IMAP4.error, OSError):
                pass

    @staticmethod
    def _drafts_folder(box: imaplib.IMAP4) -> str:
        r"""Find Drafts by its \Drafts flag: its name depends on the account's language."""
        _, lines = box.list()
        for line in lines:
            match = _LIST_LINE.match(line) if isinstance(line, bytes) else None
            if match and rb"\Drafts" in match["flags"].split():
                return match["name"].decode("ascii")
        raise FatalError("Couldn't find your Gmail Drafts folder. Is it hidden from IMAP?")

    async def send(self, message: EmailMessage) -> None:
        """Send once, and be precise about failure: was it definitely *not* sent?"""
        user, password = self._credentials()
        smtp = aiosmtplib.SMTP(
            hostname=self._s.smtp_host,
            port=self._s.smtp_port,
            start_tls=self._s.smtp_starttls,
            timeout=_TIMEOUT_S,
        )
        try:
            await smtp.connect()
            if self._s.smtp_starttls:
                await smtp.login(user, password)
        except aiosmtplib.SMTPAuthenticationError as exc:
            smtp.close()
            raise FatalError(f"Gmail rejected the app password for {user}: {exc}") from exc
        except (aiosmtplib.SMTPException, OSError) as exc:
            smtp.close()
            raise NotSentError(f"Couldn't connect to {self._s.smtp_host}: {exc}") from exc

        try:
            await smtp.send_message(message)
        except aiosmtplib.SMTPRecipientsRefused as exc:
            refused = exc.recipients[0]
            self._raise_for(refused.code, refused.message)
        except aiosmtplib.SMTPResponseException as exc:
            self._raise_for(exc.code, exc.message)
        except (aiosmtplib.SMTPException, OSError) as exc:
            raise MaybeSentError(f"The connection dropped mid-send: {exc}") from exc
        finally:
            smtp.close()

    @staticmethod
    def _raise_for(code: int, detail: str) -> None:
        if 400 <= code < 500:
            raise NotSentError(f"The mail server said try later ({code}): {detail}")
        raise RejectedError(f"The mail server refused it ({code}): {detail}")
