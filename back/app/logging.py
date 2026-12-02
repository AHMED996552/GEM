"""Logging configuration and privacy-safe structured request traces."""
from __future__ import annotations

import json
import logging
import sys
from dataclasses import asdict, dataclass
from typing import Literal


def setup_logging(level: str = "INFO") -> None:
    """Configure basic structured application logging."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


logger = logging.getLogger("gem")


@dataclass(frozen=True)
class ChatTraceEvent:
    """The permitted log record for a chat request; never carries visitor content."""

    request_id: str
    trace_id: str
    message_length: int
    plan: tuple[dict[str, str], ...]
    guard_decision: str | None
    guard_reason_code: str | None
    status: str | None
    error_code: str | None


def write_chat_trace(event: ChatTraceEvent) -> None:
    """Emit exactly the whitelisted structured fields as one log event."""
    logger.info("chat_trace %s", json.dumps(asdict(event), separators=(",", ":"), sort_keys=True))
