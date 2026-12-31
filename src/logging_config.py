"""JSON logs on stderr, tagged with the job that produced them."""

from __future__ import annotations

import contextvars
import logging
from typing import Any

from pythonjsonlogger import jsonlogger

trace_id: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="-")


class _Formatter(jsonlogger.JsonFormatter):
    def add_fields(
        self, log_record: dict[str, Any], record: logging.LogRecord, message_dict: dict[str, Any]
    ) -> None:
        super().add_fields(log_record, record, message_dict)
        log_record["time"] = self.formatTime(record)
        log_record["level"] = record.levelname
        log_record["logger"] = record.name
        log_record["trace_id"] = trace_id.get()


def setup_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(_Formatter("%(message)s"))  # type: ignore[no-untyped-call]
    logging.basicConfig(level=level.upper(), handlers=[handler], force=True)
