"""Queue worker: `python -m claims.worker`."""

from __future__ import annotations

import logging
import os
import time
from typing import Any

from claims.graph import build_graph
from claims.eventlog import log_event
from claims.notify import get_notifier, notify_status
from claims.interfaces import ClaimRepo, LLMClient, VectorStore
from claims.schemas import (
    STATUS_FAILED,
    STATUS_NEEDS_REVIEW,
    STATUS_PROCESSING,
    STATUS_SUCCEEDED,
    STATUS_UPLOADED,
)

log = logging.getLogger("claims.worker")
MAX_DEQUEUE = int(os.environ.get("WORKER_MAX_ATTEMPTS", "3"))
TERMINAL = {STATUS_SUCCEEDED, STATUS_NEEDS_REVIEW, STATUS_FAILED}


def _notify(repo: ClaimRepo, notifier: Any, document_id: str, status: str, detail: str = "") -> None:
    if notifier is None:
        return
    err = notify_status(notifier, document_id, status, detail)
    if err:
        log_event(repo, document_id, "NOTIFY", f"Email notification failed: {err}", "warning")
    elif status in {s.strip() for s in os.environ.get("NOTIFY_ON", "NEEDS_REVIEW,FAILED").split(",")}:
        log_event(repo, document_id, "NOTIFY", "Email notification sent")


def process_job(
    repo: ClaimRepo, graph: Any, message: Any, max_attempts: int = MAX_DEQUEUE, notifier: Any = None
) -> str:
    """Handle one queue message. Returns the resulting status (or 'RETRY'/'SKIPPED')."""
    document_id = message.content
    attempts = int(getattr(message, "dequeue_count", 1) or 1)
    claim = repo.get_claim(document_id)
    if claim is None or claim["status"] in TERMINAL:
        repo.delete_job(message)
        return "SKIPPED"

    log_event(repo, document_id, "PROCESSING", f"Worker picked up the claim (attempt {attempts} of {max_attempts})")
    repo.update_status(document_id, STATUS_PROCESSING, attempts=attempts)
    try:
        final = graph.invoke({"document_id": document_id})
        error = final.get("error")
    except Exception as exc:  # noqa: BLE001
        final, error = {}, f"{type(exc).__name__}: {exc}"

    if not error:
        repo.delete_job(message)
        level = "warning" if final["status"] == "NEEDS_REVIEW" else "info"
        log_event(repo, document_id, final["status"], f"Processing complete: {final['status']}", level)
        _notify(repo, notifier, document_id, final["status"])
        return final["status"]

    log.warning("claim %s attempt %s failed: %s", document_id, attempts, error)
    if attempts >= max_attempts:
        reason = f"Failed after {attempts} attempts. Last error: {error}"
        repo.update_status(document_id, STATUS_FAILED, error=reason, reasons_json="[]")
        repo.delete_job(message)
        log_event(repo, document_id, STATUS_FAILED, reason, "error")
        _notify(repo, notifier, document_id, STATUS_FAILED, "See the claim's logs for the error.")
        return STATUS_FAILED
    # Leave the message on the queue; it reappears after the visibility timeout.
    repo.update_status(document_id, STATUS_UPLOADED, error=f"Retrying after error: {error}")
    log_event(repo, document_id, "RETRY", f"Attempt {attempts} failed, will retry: {error}", "warning")
    return "RETRY"


def run_once(repo: ClaimRepo, graph: Any, notifier: Any = None) -> int:
    messages = repo.receive_jobs()
    for message in messages:
        process_job(repo, graph, message, notifier=notifier)
    return len(messages)


def main() -> None:
    from claims.azure_store import AzureClaimStore
    from claims.indexer import index_text, open_collection
    from claims.llm import get_llm_client
    from claims.vectorstore import get_policy_store

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    repo = AzureClaimStore.from_env()
    llm: LLMClient = get_llm_client()
    policies: VectorStore = get_policy_store(llm)
    graph = build_graph(
        repo, llm, policies, indexer=lambda doc_id, text: index_text(doc_id, text, open_collection())
    )
    notifier = get_notifier()
    log.info("Email notifications: %s", "enabled" if notifier else "disabled")
    log.info("Worker started; polling queue (policy rules loaded: %s)", policies.count())
    while True:
        try:
            handled = run_once(repo, graph, notifier)
        except Exception:  # noqa: BLE001 - keep polling through storage blips
            log.exception("poll failed")
            handled = 0
        if not handled:
            time.sleep(2)


if __name__ == "__main__":
    main()
