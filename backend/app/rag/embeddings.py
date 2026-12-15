"""Embedding generation via local Ollama (with clean error handling)."""

import httpx

from app.config import get_settings


class EmbeddingError(RuntimeError):
    """Raised when embedding generation fails."""


EMBEDDING_DIM = 768


def embed_texts(texts: list[str], model: str | None = None) -> list[list[float]]:
    """Generate 768-dim embeddings for a batch of texts using Ollama /api/embed."""
    if not texts:
        return []
    settings = get_settings()
    target_model = model or settings.ollama_embed_model
    url = f"{settings.ollama_base_url.rstrip('/')}/api/embed"

    try:
        with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
            resp = client.post(url, json={"model": target_model, "input": texts})
            if resp.status_code == 404:
                # Fallback to legacy /api/embeddings single-item endpoint
                vectors: list[list[float]] = []
                legacy_url = f"{settings.ollama_base_url.rstrip('/')}/api/embeddings"
                for text in texts:
                    r = client.post(legacy_url, json={"model": target_model, "prompt": text})
                    r.raise_for_status()
                    vectors.append(r.json()["embedding"])
                return vectors
            resp.raise_for_status()
            data = resp.json()
            embeddings = data.get("embeddings")
            if not embeddings or len(embeddings) != len(texts):
                raise EmbeddingError("Unexpected embedding count returned by Ollama.")
            return embeddings
    except httpx.HTTPError as exc:
        raise EmbeddingError(f"Ollama embedding request failed: {exc}") from exc


def embed_query(text: str, model: str | None = None) -> list[float]:
    """Embed a single search query."""
    return embed_texts([text], model=model)[0]
