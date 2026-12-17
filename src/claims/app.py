"""Claim intake API. Storage is the local Azure emulator."""

from __future__ import annotations

from typing import Any, Protocol

from fastapi import FastAPI, File, HTTPException, UploadFile

from claims.azure_store import AzureClaimStore
from claims.indexer import index_claim, open_collection, search_claim

PDF_CONTENT_TYPE = "application/pdf"


class ClaimStore(Protocol):
    def create_claim(self, filename: str, content: bytes) -> dict[str, Any]: ...

    def get_claim(self, document_id: str) -> dict[str, Any] | None: ...


def create_app(store: ClaimStore | None = None) -> FastAPI:
    claim_store = store or AzureClaimStore.from_env()
    app = FastAPI(title="Patient Claims Processing")
    app.state.store = claim_store

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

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
