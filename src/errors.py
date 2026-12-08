"""How a job failed decides what happens to it next."""

from __future__ import annotations


class FatalError(Exception):
    """Setup is broken (bad key, budget spent). Stop the run; don't blame the job."""


class RetryableError(Exception):
    """Might work later. Retry with backoff, up to the attempt limit."""


class PermanentError(Exception):
    """Will never work for this job. Flag it for a human."""


class DeferredError(Exception):
    """Nothing is wrong, but not yet (e.g. a sending cap). Costs no attempt."""

    def __init__(self, seconds: float, reason: str) -> None:
        super().__init__(reason)
        self.seconds = seconds


class NotSentError(RetryableError):
    """The mail server failed before accepting the message, so a retry is safe."""


class RejectedError(PermanentError):
    """The mail server refused this recipient or message."""


class MaybeSentError(PermanentError):
    """The connection died mid-send. Retrying could email someone twice."""
