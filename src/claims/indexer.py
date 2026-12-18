"""Read a claim PDF from local Azure storage and store chunks in Chroma."""

from __future__ import annotations

import os
from io import BytesIO
from typing import Any, Callable

import httpx
from pypdf import PdfReader

from claims.azure_store import AzureClaimStore
from claims.ocr import read_pdf_text

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
EMBED_MODEL = os.environ.get("OLLAMA_EMBED_MODEL", "nomic-embed-text")
COLLECTION_NAME = "claims"


def index_claim(
    store: AzureClaimStore,
    document_id: str,
    collection: Any,
    embed: Callable[[list[str]], list[list[float]]] | None = None,
) -> dict[str, Any]:
    pdf_bytes = store.download_pdf(document_id)
    return index_text(document_id, read_pdf_text(pdf_bytes)[0], collection, embed)


def index_text(
    document_id: str,
    text: str,
    collection: Any,
    embed: Callable[[list[str]], list[list[float]]] | None = None,
) -> dict[str, Any]:
    chunks = chunk_text(text)
    if not chunks:
        raise ValueError("The PDF has no readable text")

    vectors = (embed or embed_texts)(chunks)
    ids = [f"{document_id}:{index}" for index in range(len(chunks))]
    existing = collection.get(where={"document_id": document_id})
    if existing["ids"]:
        collection.delete(ids=existing["ids"])
    collection.add(
        ids=ids,
        documents=chunks,
        embeddings=vectors,
        metadatas=[{"document_id": document_id, "chunk": index} for index in range(len(chunks))],
    )
    return {"document_id": document_id, "chunks": len(chunks)}


def search_claim(collection: Any, document_id: str, query: str, limit: int = 3) -> list[dict[str, Any]]:
    result = collection.query(
        query_embeddings=embed_texts([query]),
        n_results=limit,
        where={"document_id": document_id},
    )
    matches: list[dict[str, Any]] = []
    documents = result.get("documents") or [[]]
    distances = result.get("distances") or [[]]
    for text, distance in zip(documents[0], distances[0]):
        matches.append({"text": text, "distance": distance})
    return matches


def extract_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(pdf_bytes))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def chunk_text(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def embed_texts(texts: list[str]) -> list[list[float]]:
    response = httpx.post(
        f"{OLLAMA_URL}/api/embed",
        json={"model": EMBED_MODEL, "input": texts},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["embeddings"]


def open_collection(path: str = "chroma") -> Any:
    import chromadb

    client = chromadb.PersistentClient(path=path)
    return client.get_or_create_collection(name=COLLECTION_NAME)
