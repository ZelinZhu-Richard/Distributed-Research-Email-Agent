import asyncio
import imaplib
import socket
from email import message_from_bytes
from uuid import uuid4

import pytest
from aiosmtpd.controller import Controller

from src.errors import FatalError, MaybeSentError, NotSentError, RejectedError, RetryableError
from src.mailer import Gmail, build_message
from src.profile import Profile
from tests.conftest import PROFILE, make_settings


def message(to="jane@u.edu", **extra):
    return build_message(
        settings=make_settings(),
        profile=Profile.model_validate({**PROFILE, **extra}),
        contact_id=uuid4(),
        to_name="José Núñez, PhD",
        to_email=to,
        subject="Hello – there",
        body="Dear José,\n\nHi.",
    )


def test_message_has_the_right_headers_and_sign_off():
    m = message(reply_to="jordan@school.edu")
    assert m["From"] == "Jordan Example <jordan@gmail.com>"
    assert m["To"].addresses[0].addr_spec == "jane@u.edu"
    assert m["Reply-To"] == "jordan@school.edu"
    assert m.get_content().endswith("Hi.\n\nBest,\nJordan Example\nhttps://jordan.example.com\n")
    assert message(to=None)["To"] is None


def test_header_injection_is_impossible():
    with pytest.raises(ValueError):
        build_message(
            settings=make_settings(), profile=Profile.model_validate(PROFILE), contact_id=uuid4(),
            to_name="X", to_email="a@b.co", subject="Hi\nBcc: all@corp.com", body="x",
        )  # fmt: skip


class Server:
    def __init__(self, rcpt="250 OK", data="250 OK", drop=False):
        self.rcpt, self.data, self.drop, self.got = rcpt, data, drop, []

    async def handle_RCPT(self, server, session, envelope, address, options):  # noqa: N802
        if self.rcpt.startswith("250"):
            envelope.rcpt_tos.append(address)
        return self.rcpt

    async def handle_DATA(self, server, session, envelope):  # noqa: N802
        self.got.append(envelope)
        if self.drop:
            server.transport.abort()
            await asyncio.sleep(0)
        return self.data


@pytest.fixture
def smtp():
    running = []

    def start(**kwargs):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        handler = Server(**kwargs)
        controller = Controller(handler, hostname="127.0.0.1", port=port)
        controller.start()
        running.append(controller)
        settings = make_settings(smtp_host="127.0.0.1", smtp_port=port, smtp_starttls=False)
        return Gmail(settings), handler

    yield start
    for controller in running:
        controller.stop()


async def test_send(smtp):
    gmail, server = smtp()
    await gmail.send(message())
    assert server.got[0].rcpt_tos == ["jane@u.edu"]


@pytest.mark.parametrize(
    "behavior, error",
    [
        ({"rcpt": "550 No such user"}, RejectedError),
        ({"rcpt": "451 Try later"}, NotSentError),
        ({"data": "554 Looks like spam"}, RejectedError),
        ({"data": "452 Try later"}, NotSentError),
        ({"drop": True}, MaybeSentError),
    ],
)
async def test_send_failures_say_whether_it_is_safe_to_retry(smtp, behavior, error):
    gmail, _ = smtp(**behavior)
    with pytest.raises(error):
        await gmail.send(message())


async def test_server_down_is_safe_to_retry():
    with pytest.raises(NotSentError):
        settings = make_settings(smtp_host="127.0.0.1", smtp_port=1, smtp_starttls=False)
        await Gmail(settings).send(message())


class FakeImap:
    """Gmail's IMAP as seen from an account set to Chinese."""

    def __init__(self, password_ok=True):
        self.password_ok, self.saved, self.passwords = password_ok, [], []

    def login(self, user, password):
        self.passwords.append(password)
        if not self.password_ok:
            raise imaplib.IMAP4.error("Invalid credentials")

    def list(self):
        return "OK", [
            b'(\\HasNoChildren) "/" "INBOX"',
            b'(\\HasNoChildren \\Drafts) "/" "[Gmail]/&g0l6Pw-"',
            None,
        ]

    def select(self, name, readonly):
        assert readonly

    def search(self, charset, *criteria):
        wanted = criteria[-1].strip('"')
        hits = [m for _, m in self.saved if message_from_bytes(m)["Message-ID"] == wanted]
        return "OK", [b"1" if hits else b""]

    def append(self, name, flags, when, raw):
        self.saved.append((name, raw))
        return "OK", []

    def logout(self): ...


async def test_draft_goes_to_the_drafts_folder_in_any_language_exactly_once(monkeypatch):
    box = FakeImap()
    gmail = Gmail(make_settings())
    monkeypatch.setattr(gmail, "_connect", lambda: box)
    m = message()
    await gmail.save_draft(m)
    await gmail.save_draft(m)
    assert [name for name, _ in box.saved] == ['"[Gmail]/&g0l6Pw-"']
    assert box.passwords[0] == "abcdefghijklmnop"


async def test_wrong_password_stops_everything(monkeypatch):
    gmail = Gmail(make_settings())
    monkeypatch.setattr(gmail, "_connect", lambda: FakeImap(password_ok=False))
    with pytest.raises(FatalError, match="app password"):
        await gmail.check()


async def test_gmail_unreachable_is_retryable():
    with pytest.raises(RetryableError):
        await Gmail(make_settings(imap_host="127.0.0.1")).check()
