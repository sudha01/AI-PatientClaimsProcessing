"""Vector store implementations and provider selection."""

from __future__ import annotations

import os
from typing import Any

from claims.interfaces import LLMClient, VectorStore

POLICY_COLLECTION = "policy_rules"
CHROMA_PATH = os.environ.get("CHROMA_PATH", "chroma")


class ChromaStore:
    """Chroma collection with embeddings supplied by the LLM client."""

    def __init__(self, embedder: LLMClient, collection_name: str = POLICY_COLLECTION, path: str = CHROMA_PATH) -> None:
        import chromadb

        self.embedder = embedder
        self.collection = chromadb.PersistentClient(path=path).get_or_create_collection(name=collection_name)

    def add(self, ids: list[str], documents: list[str], metadatas: list[dict[str, Any]]) -> None:
        self.collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=self.embedder.embed(documents),
            metadatas=metadatas,
        )

    def query(self, text: str, limit: int = 4) -> list[dict[str, Any]]:
        total = self.collection.count()
        if total == 0:
            return []
        result = self.collection.query(
            query_embeddings=self.embedder.embed([text]),
            n_results=min(limit, total),
        )
        return [
            {"id": item_id, "text": doc, "metadata": meta or {}, "distance": dist}
            for item_id, doc, meta, dist in zip(
                result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
            )
        ]

    def count(self) -> int:
        return self.collection.count()

    def ping(self) -> bool:
        try:
            self.collection.count()
            return True
        except Exception:
            return False


def get_policy_store(embedder: LLMClient) -> VectorStore:
    """Pick the vector backend from VECTOR_PROVIDER. Only Chroma is implemented today."""
    provider = os.environ.get("VECTOR_PROVIDER", "chroma").lower()
    if provider == "chroma":
        return ChromaStore(embedder)
    raise ValueError(f"Unsupported VECTOR_PROVIDER '{provider}'. Implement VectorStore for it and register here.")
