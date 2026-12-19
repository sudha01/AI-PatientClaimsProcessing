"""Claim intake API. Storage is the local Azure emulator."""

from __future__ import annotations

import json
import os
from typing import Any, Protocol

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from claims.azure_store import AzureClaimStore
from claims.eventlog import log_event
from claims.indexer import index_claim, open_collection, search_claim
from claims.interfaces import LLMClient, VectorStore
from claims.llm import get_llm_client
from claims.notify import get_notifier, notify_status
from claims.schemas import ExtractedClaim
from claims.validation import status_for, validate_claim
from claims.vectorstore import get_policy_store

PDF_CONTENT_TYPE = "application/pdf"
DEFAULT_CORS_ORIGINS = ",".join(
    f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (3000, 4200, 5173, 8080)
)


class ClaimStore(Protocol):
    def create_claim(self, filename: str, content: bytes) -> dict[str, Any]: ...

    def get_claim(self, document_id: str) -> dict[str, Any] | None: ...


def create_app(
    store: ClaimStore | None = None,
    llm: LLMClient | None = None,
    policies: VectorStore | None = None,
) -> FastAPI:
    claim_store = store or AzureClaimStore.from_env()
    notifier = get_notifier()
    app = FastAPI(title="Patient Claims Processing")
    app.state.store = claim_store
    origins = os.environ.get("CORS_ORIGINS", DEFAULT_CORS_ORIGINS).split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in origins if origin.strip()],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def check_ollama() -> bool:
        try:
            return (llm or get_llm_client()).ping()
        except Exception:
            return False

    def check_chroma() -> bool:
        try:
            return (policies or get_policy_store(llm or get_llm_client())).ping()
        except Exception:
            return False

    @app.get("/health")
    def health() -> dict[str, Any]:
        ping = getattr(claim_store, "ping", None)
        checks = {
            "floci": bool(ping()) if ping else True,
            "ollama": check_ollama(),
            "chroma": check_chroma(),
        }
        return {"status": "ok" if all(checks.values()) else "degraded", "checks": checks}

    @app.get("/claims")
    def list_claims() -> list[dict[str, Any]]:
        return claim_store.list_claims()  # type: ignore[attr-defined]

    @app.get("/claims/{document_id}/pdf")
    def get_pdf(document_id: str) -> StreamingResponse:
        if claim_store.get_claim(document_id) is None:
            raise HTTPException(status_code=404, detail="Claim not found")
        content = claim_store.download_pdf(document_id)  # type: ignore[attr-defined]
        return StreamingResponse(
            iter([content]),
            media_type=PDF_CONTENT_TYPE,
            headers={"Content-Disposition": f'inline; filename="{document_id}.pdf"'},
        )

    @app.get("/claims/{document_id}/logs")
    def get_logs(document_id: str) -> dict[str, Any]:
        if claim_store.get_claim(document_id) is None:
            raise HTTPException(status_code=404, detail="Claim not found")
        return {"document_id": document_id, "entries": claim_store.get_log(document_id)}  # type: ignore[attr-defined]

    @app.get("/claims/{document_id}/result")
    def get_result(document_id: str) -> dict[str, Any]:
        result = claim_store.get_result(document_id)  # type: ignore[attr-defined]
        if result is None:
            raise HTTPException(status_code=404, detail="Claim not found")
        return result

    @app.post("/claims", status_code=202)
    async def create_claim(file: UploadFile = File(...)) -> dict[str, Any]:
        content = await file.read()
        filename = file.filename or "claim.pdf"
        if not _is_pdf(filename, file.content_type, content):
            raise HTTPException(status_code=400, detail="A PDF file is required")
        if not content:
            raise HTTPException(status_code=400, detail="The PDF is empty")
        record = claim_store.create_claim(filename, content)
        return {
            "document_id": record["document_id"],
            "status": record["status"],
        }

    @app.delete("/claims/{document_id}", status_code=204)
    def delete_claim(document_id: str) -> None:
        if not claim_store.delete_claim(document_id):  # type: ignore[attr-defined]
            raise HTTPException(status_code=404, detail="Claim not found")
        try:  # search chunks are best effort
            collection = open_collection()
            existing = collection.get(where={"document_id": document_id})
            if existing["ids"]:
                collection.delete(ids=existing["ids"])
        except Exception:  # noqa: BLE001
            pass

    @app.put("/claims/{document_id}/result")
    def save_review(document_id: str, claim: ExtractedClaim) -> dict[str, Any]:
        """Save reviewer corrections, re-run the business checks and update the status."""
        if claim_store.get_claim(document_id) is None:
            raise HTTPException(status_code=404, detail="Claim not found")
        findings = validate_claim(claim)
        status = status_for(findings)
        claim_store.update_status(  # type: ignore[attr-defined]
            document_id,
            status,
            result_json=json.dumps(claim.model_dump(mode="json")),
            findings_json=json.dumps([f.model_dump() for f in findings]),
            reasons_json=json.dumps([f.message for f in findings if f.severity == "error"]),
            error="",
        )
        log_event(claim_store, document_id, status, f"Reviewer saved corrections; status is {status}")
        if status == "SUCCEEDED":
            err = notify_status(
                notifier, document_id, status, "The claim was approved after review.", always=True
            )
            if notifier is not None:
                msg = f"Approval email failed: {err}" if err else "Approval email sent"
                log_event(claim_store, document_id, "NOTIFY", msg, "warning" if err else "info")
        return claim_store.get_result(document_id)  # type: ignore[attr-defined]

    @app.get("/claims/{document_id}")
    def get_claim(document_id: str) -> dict[str, Any]:
        record = claim_store.get_claim(document_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Claim not found")
        return record

    @app.post("/claims/{document_id}/index")
    def index_document(document_id: str) -> dict[str, Any]:
        if claim_store.get_claim(document_id) is None:
            raise HTTPException(status_code=404, detail="Claim not found")
        try:
            return index_claim(claim_store, document_id, open_collection())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/claims/{document_id}/search")
    def search_document(document_id: str, q: str) -> dict[str, Any]:
        return {"document_id": document_id, "query": q, "matches": search_claim(open_collection(), document_id, q)}

    return app


def _is_pdf(filename: str, content_type: str | None, content: bytes) -> bool:
    if filename.lower().endswith(".pdf"):
        return True
    if content_type == PDF_CONTENT_TYPE:
        return True
    return content.startswith(b"%PDF")
