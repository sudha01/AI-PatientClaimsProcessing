"""LLM client implementations and provider selection."""

from __future__ import annotations

import os

import httpx

from claims.interfaces import LLMClient

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
CHAT_MODEL = os.environ.get("OLLAMA_CHAT_MODEL", "llama3.2")
EMBED_MODEL = os.environ.get("OLLAMA_EMBED_MODEL", "nomic-embed-text")


class OllamaClient:
    def __init__(self, base_url: str = OLLAMA_URL, chat_model: str = CHAT_MODEL, embed_model: str = EMBED_MODEL) -> None:
        self.base_url = base_url.rstrip("/")
        self.chat_model = chat_model
        self.embed_model = embed_model

    def generate_json(self, system: str, prompt: str) -> str:
        response = httpx.post(
            f"{self.base_url}/api/chat",
            json={
                "model": self.chat_model,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=300,
        )
        response.raise_for_status()
        return response.json()["message"]["content"]

    def embed(self, texts: list[str]) -> list[list[float]]:
        response = httpx.post(
            f"{self.base_url}/api/embed",
            json={"model": self.embed_model, "input": texts},
            timeout=120,
        )
        response.raise_for_status()
        return response.json()["embeddings"]

    def ping(self) -> bool:
        try:
            return httpx.get(f"{self.base_url}/api/tags", timeout=3).status_code == 200
        except httpx.HTTPError:
            return False


def get_llm_client() -> LLMClient:
    """Pick the LLM backend from LLM_PROVIDER. Only Ollama is implemented today."""
    provider = os.environ.get("LLM_PROVIDER", "ollama").lower()
    if provider == "ollama":
        return OllamaClient()
    raise ValueError(f"Unsupported LLM_PROVIDER '{provider}'. Implement LLMClient for it and register here.")
