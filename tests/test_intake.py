from fastapi.testclient import TestClient

from claims.app import create_app

PDF = b"%PDF-1.4 local claim"


class FakeLLM:
    def ping(self) -> bool:
        return True


class FakeVectors:
    def ping(self) -> bool:
        return True


class MemoryStore:
    def __init__(self) -> None:
        self.records: dict[str, dict] = {}
        self.blobs: dict[str, bytes] = {}
        self.messages: list[str] = []

    def create_claim(self, filename: str, content: bytes) -> dict:
        document_id = "doc-1"
        record = {
            "document_id": document_id,
            "filename": filename,
            "status": "UPLOADED",
            "blob_name": f"{document_id}.pdf",
            "created_at": "2026-12-17T00:00:00+00:00",
            "updated_at": "2026-12-17T00:00:00+00:00",
            "size_bytes": len(content),
        }
        self.records[document_id] = record
        self.blobs[record["blob_name"]] = content
        self.messages.append(document_id)
        return record

    def get_claim(self, document_id: str) -> dict | None:
        return self.records.get(document_id)


def test_health() -> None:
    client = TestClient(create_app(MemoryStore(), FakeLLM(), FakeVectors()))
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["checks"]["ollama"] is True


def test_upload_returns_accepted() -> None:
    store = MemoryStore()
    client = TestClient(create_app(store))
    response = client.post(
        "/claims",
        files={"file": ("claim.pdf", PDF, "application/pdf")},
    )
    assert response.status_code == 202
    assert response.json() == {"document_id": "doc-1", "status": "UPLOADED"}
    assert store.blobs["doc-1.pdf"] == PDF
    assert store.messages == ["doc-1"]

    claim = client.get("/claims/doc-1")
    assert claim.status_code == 200
    assert claim.json()["filename"] == "claim.pdf"


def test_rejects_non_pdf() -> None:
    client = TestClient(create_app(MemoryStore()))
    response = client.post(
        "/claims",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 400


def test_missing_claim_is_not_found() -> None:
    client = TestClient(create_app(MemoryStore()))
    response = client.get("/claims/missing")
    assert response.status_code == 404
