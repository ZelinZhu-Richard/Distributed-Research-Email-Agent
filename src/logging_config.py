"""Structured JSON logging with trace-ID propagation.

Every log record includes:
  - timestamp (ISO-8601)
  - level
  - logger name
  - message
  - trace_id  (contextvar, set per-task for request correlation)
"""

from __future__ import annotations

import logging
import contextvars
import uuid
from typing import Any

from pythonjsonlogger import jsonlogger

from src.config import settings

# ── Trace ID context variable ────────────────────────────────────────────
trace_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar(
    "trace_id", default="no-trace"
)


def new_trace_id() -> str:
    """Generate and set a new trace ID in the current context."""
    tid = uuid.uuid4().hex[:12]
    trace_id_ctx.set(tid)
    return tid


class _TraceIdFilter(logging.Filter):
    """Inject the current trace_id into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.trace_id = trace_id_ctx.get()  # type: ignore[attr-defined]
        return True


class _CustomJsonFormatter(jsonlogger.JsonFormatter):
    """Extend python-json-logger with required fields."""

    def add_fields(
        self,
        log_record: dict[str, Any],
        record: logging.LogRecord,
        message_dict: dict[str, Any],
    ) -> None:
        super().add_fields(log_record, record, message_dict)
        log_record["timestamp"] = self.formatTime(record)
        log_record["level"] = record.levelname
        log_record["logger"] = record.name
        log_record["trace_id"] = getattr(record, "trace_id", "no-trace")


def setup_logging() -> None:
    """Configure the root logger with JSON output to stdout."""
    handler = logging.StreamHandler()
    formatter = _CustomJsonFormatter(
        fmt="%(timestamp)s %(level)s %(logger)s %(message)s %(trace_id)s"
    )
    handler.setFormatter(formatter)
    handler.addFilter(_TraceIdFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(settings.log_level.upper())
