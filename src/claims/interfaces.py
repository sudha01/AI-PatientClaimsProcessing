"""Small interfaces so Ollama/Chroma can be swapped for cloud services."""

from __future__ import annotations

from typing import Any, Protocol


class LLMClient(Protocol):
    def generate_json(self, system: str, prompt: str) -> str:
        """Return the raw model reply, expected to be a JSON object."""

    def embed(self, texts: list[str]) -> list[list[float]]: ...

    def ping(self) -> bool: ...


class VectorStore(Protocol):
    def add(self, ids: list[str], documents: list[str], metadatas: list[dict[str, Any]]) -> None: ...

    def query(self, text: str, limit: int = 4) -> list[dict[str, Any]]:
        """Return [{"id", "text", "metadata", "distance"}] best match first."""

    def count(self) -> int: ...

    def ping(self) -> bool: ...


class ClaimRepo(Protocol):
    """What the worker needs from claim storage."""

    def download_pdf(self, document_id: str) -> bytes: ...

    def get_claim(self, document_id: str) -> dict[str, Any] | None: ...

    def update_status(self, document_id: str, status: str, **fields: Any) -> None: ...

    def receive_jobs(self, max_messages: int = 5, visibility_timeout: int = 60) -> list[Any]: ...

    def delete_job(self, message: Any) -> None: ...

    def append_log(self, document_id: str, step: str, message: str, level: str = "info") -> None: ...
