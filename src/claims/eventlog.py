"""Best-effort per-claim processing log (stored as a JSON-lines blob next to the PDF)."""

from __future__ import annotations

import logging
from typing import Any

_log = logging.getLogger(__name__)


def log_event(repo: Any, document_id: str, step: str, message: str, level: str = "info") -> None:
    """Append one event; logging problems must never break claim processing."""
    append = getattr(repo, "append_log", None)
    if append is None:
        return
    try:
        append(document_id, step, message, level)
    except Exception as exc:  # noqa: BLE001
        _log.warning("could not write processing log for %s: %s", document_id, exc)
