"""Worker graph, validation and new endpoint tests using fakes (no network)."""

from __future__ import annotations

import json
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

from fastapi.testclient import TestClient

from claims.app import create_app
from claims.graph import build_graph, parse_extraction
from claims.policies import POLICY_RULES, seed_policies
from claims.schemas import ExtractedClaim
from claims.validation import validate_claim
from claims.worker import process_job

GOOD = {
    "patient_name": "Jane Synthetic", "patient_dob": "1980-01-02", "codes": ["00002-7510-01"],
    "gross_charges": 1000, "insurance_paid": 700, "discount": 200, "patient_responsibility": 100,
    "confidence": 0.95,
}


class FakeRepo:
    def __init__(self, status: str = "UPLOADED") -> None:
        self.row: dict[str, Any] = {"document_id": "d1", "status": status, "filename": "c.pdf"}
        self.deleted: list[Any] = []
        self.logs: list[dict] = []
        self.history: list[str] = []

    def download_pdf(self, document_id: str) -> bytes:
        return b"pdf"

    def get_claim(self, document_id: str) -> dict | None:
        return self.row if document_id == "d1" else None

    def update_status(self, document_id: str, status: str, **fields: Any) -> None:
        self.row.update(fields, status=status)
        self.history.append(status)

    def receive_jobs(self, max_messages: int = 5, visibility_timeout: int = 60) -> list:
        return []

    def delete_job(self, message: Any) -> None:
        self.deleted.append(message)

    def append_log(self, document_id: str, step: str, message: str, level: str = "info") -> None:
        self.logs.append({"level": level, "step": step, "message": message})

    def get_log(self, document_id: str) -> list[dict]:
        return self.logs

    def list_claims(self) -> list[dict]:
        return [self.row]

    def get_result(self, document_id: str) -> dict | None:
        if document_id != "d1":
            return None
        return {"document_id": "d1", "status": self.row["status"], "extracted": GOOD, "findings": [], "reasons": [], "error": None}

    def delete_claim(self, document_id: str) -> bool:
        return document_id == "d1"

    def ping(self) -> bool:
        return True


class FakeLLM:
    def __init__(self, reply: str | Exception) -> None:
        self.reply = reply

    def generate_json(self, system: str, prompt: str) -> str:
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[0.0] for _ in texts]

    def ping(self) -> bool:
        return True


class FakeVectors:
    def __init__(self) -> None:
        self.items: dict[str, str] = {}

    def add(self, ids: list[str], documents: list[str], metadatas: list[dict]) -> None:
        self.items.update(zip(ids, documents))

    def query(self, text: str, limit: int = 4) -> list[dict]:
        return [{"id": k, "text": v, "metadata": {}, "distance": 0.0} for k, v in list(self.items.items())[:limit]]

    def count(self) -> int:
        return len(self.items)

    def ping(self) -> bool:
        return True


def run(reply: str | Exception, monkeypatch, dequeue: int = 1, max_attempts: int = 3, indexer=None, notifier=None):
    monkeypatch.setattr(
        "claims.graph.read_pdf_pages",
        lambda pdf: [{"page": 1, "text": "Patient Name: Jane Synthetic", "source": "pdf-text"}],
    )
    repo, vectors = FakeRepo(), FakeVectors()
    seed_policies(vectors)
    graph = build_graph(repo, FakeLLM(reply), vectors, indexer=indexer)
    message = SimpleNamespace(content="d1", dequeue_count=dequeue)
    outcome =     process_job(repo, graph, message, max_attempts, notifier=notifier)
    return repo, message, outcome


def test_seed_has_five_to_eight_rules() -> None:
    assert 5 <= len(POLICY_RULES) <= 8


def test_validation_passes_and_detects_mismatch() -> None:
    claim = ExtractedClaim.model_validate(GOOD)
    assert not [f for f in validate_claim(claim) if f.severity == "error"]
    bad = claim.model_copy(update={"patient_responsibility": Decimal("150")})
    codes = {f.code for f in validate_claim(bad)}
    assert "AMOUNT_MISMATCH" in codes


def test_validation_missing_fields_and_low_confidence() -> None:
    claim = ExtractedClaim(confidence=0.3)
    codes = {f.code for f in validate_claim(claim)}
    assert {"LOW_CONFIDENCE", "MISSING_FIELDS", "MISSING_CODES"} <= codes


def test_parse_rejects_unknown_keys_and_bad_confidence() -> None:
    for payload in ({**GOOD, "extra": 1}, {**GOOD, "confidence": 5}):
        try:
            parse_extraction(json.dumps(payload))
        except ValueError:
            continue
        raise AssertionError("expected ValueError")


def test_money_strings_are_parsed() -> None:
    claim = parse_extraction(json.dumps({**GOOD, "gross_charges": "$1,000.00"}))
    assert claim.gross_charges == Decimal("1000.00")


def test_worker_success(monkeypatch) -> None:
    repo, message, outcome = run(json.dumps(GOOD), monkeypatch)
    assert outcome == "SUCCEEDED"
    assert repo.history == ["PROCESSING", "SUCCEEDED"]
    assert repo.deleted == [message]
    assert json.loads(repo.row["result_json"])["patient_name"] == "Jane Synthetic"
    steps = [entry["step"] for entry in repo.logs]
    assert steps == ["PROCESSING", "download", "extract_text", "llm_extract", "retrieve_rules", "validate", "save", "index", "SUCCEEDED"]


def test_logs_endpoint() -> None:
    repo = FakeRepo()
    repo.logs.append({"level": "info", "step": "download", "message": "ok"})
    client = TestClient(create_app(repo, FakeLLM("{}"), FakeVectors()))
    assert client.get("/claims/d1/logs").json()["entries"][0]["step"] == "download"
    assert client.get("/claims/nope/logs").status_code == 404

def test_worker_mismatch_needs_review(monkeypatch) -> None:
    repo, _, outcome = run(json.dumps({**GOOD, "patient_responsibility": 5}), monkeypatch)
    assert outcome == "NEEDS_REVIEW"
    assert "does not equal" in json.loads(repo.row["reasons_json"])[0]


def test_worker_invalid_json_needs_review(monkeypatch) -> None:
    repo, message, outcome = run("not json", monkeypatch)
    assert outcome == "NEEDS_REVIEW"
    assert repo.deleted == [message]
    assert "schema validation" in json.loads(repo.row["reasons_json"])[0]


class FakeNotifier:
    def __init__(self, fail: bool = False) -> None:
        self.sent, self.fail = [], fail

    def send(self, subject: str, body: str) -> None:
        if self.fail:
            raise OSError("smtp down")
        self.sent.append((subject, body))


def test_notifies_on_needs_review_only_and_without_phi(monkeypatch) -> None:
    n = FakeNotifier()
    run(json.dumps({**GOOD, "patient_responsibility": 5}), monkeypatch, notifier=n)
    assert len(n.sent) == 1 and "NEEDS_REVIEW" in n.sent[0][0]
    assert "Jane" not in n.sent[0][1]
    n2 = FakeNotifier()
    run(json.dumps(GOOD), monkeypatch, notifier=n2)
    assert n2.sent == []


def test_notification_failure_does_not_change_status(monkeypatch) -> None:
    _, _, outcome = run(json.dumps({**GOOD, "patient_responsibility": 5}), monkeypatch, notifier=FakeNotifier(fail=True))
    assert outcome == "NEEDS_REVIEW"


def test_worker_retries_then_fails(monkeypatch) -> None:
    repo, message, outcome = run(RuntimeError("ollama down"), monkeypatch, dequeue=1)
    assert outcome == "RETRY" and repo.deleted == [] and repo.row["status"] == "UPLOADED"
    repo, message, outcome = run(RuntimeError("ollama down"), monkeypatch, dequeue=3)
    assert outcome == "FAILED" and repo.deleted == [message]
    assert "ollama down" in repo.row["error"]


def test_success_is_indexed_automatically_but_not_needs_review(monkeypatch) -> None:
    calls = []
    run(json.dumps(GOOD), monkeypatch, indexer=lambda doc, text: calls.append((doc, text)))
    assert calls == [("d1", "Patient Name: Jane Synthetic")]
    calls.clear()
    run(json.dumps({**GOOD, "patient_responsibility": 5}), monkeypatch, indexer=lambda d, t: calls.append(d))
    assert calls == []


def test_indexing_failure_does_not_fail_claim(monkeypatch) -> None:
    def boom(doc, text):
        raise RuntimeError("chroma down")

    repo, message, outcome = run(json.dumps(GOOD), monkeypatch, indexer=boom)
    assert outcome == "SUCCEEDED" and repo.deleted == [message]


def test_worker_skips_finished_claims(monkeypatch) -> None:
    repo = FakeRepo(status="SUCCEEDED")
    message = SimpleNamespace(content="d1", dequeue_count=1)
    assert process_job(repo, object(), message) == "SKIPPED"
    assert repo.deleted == [message]


def test_new_endpoints() -> None:
    repo = FakeRepo()
    repo.download_pdf = lambda document_id: b"%PDF-1.4 x"  # type: ignore[method-assign]
    client = TestClient(create_app(repo, FakeLLM("{}"), FakeVectors()))

    assert client.get("/claims").json()[0]["document_id"] == "d1"
    pdf = client.get("/claims/d1/pdf")
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.headers["content-disposition"].startswith("inline")
    assert client.get("/claims/d1/result").json()["extracted"]["patient_name"] == "Jane Synthetic"
    assert client.get("/claims/nope/pdf").status_code == 404
    assert client.get("/claims/nope/result").status_code == 404
    health = client.get("/health").json()
    assert health == {"status": "ok", "checks": {"floci": True, "ollama": True, "chroma": True}}
    cors = client.options(
        "/claims", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"}
    )
    assert cors.headers["access-control-allow-origin"] == "http://localhost:5173"

    assert client.delete("/claims/nope").status_code == 404
    assert client.delete("/claims/d1").status_code == 204
    saved = client.put("/claims/d1/result", json={**GOOD, "patient_responsibility": "5"})
    assert saved.status_code == 200 and repo.row["status"] == "NEEDS_REVIEW"
    assert client.put("/claims/d1/result", json={**GOOD, "bogus": 1}).status_code == 422
