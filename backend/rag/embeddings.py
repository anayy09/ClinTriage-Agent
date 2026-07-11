"""Text embedders.

Two implementations behind one interface:

- EndpointEmbedder calls the configured OpenAI-compatible /embeddings endpoint.
  This is the production path and needs no local model weights or torch.
- HashingEmbedder is a deterministic, offline bag-of-words embedder used to keep
  the retrieval unit tests hermetic and reproducible. It captures lexical
  overlap, which is enough to prove the store + retrieval mechanics on a small
  corpus without a network call.
"""

from __future__ import annotations

import hashlib
import re
from typing import Protocol, runtime_checkable

import httpx

from backend.config import get_settings


@runtime_checkable
class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...

    @property
    def name(self) -> str: ...


class EndpointEmbedder:
    """Embeds via an OpenAI-compatible POST {base_url}/embeddings."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ) -> None:
        s = get_settings()
        self._base_url = (base_url or s.model_api_base_url).rstrip("/")
        self._api_key = api_key or s.model_api_key
        self._model = model or s.embedding_model
        self._timeout = timeout if timeout is not None else s.request_timeout_seconds

    @property
    def name(self) -> str:
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        resp = httpx.post(
            f"{self._base_url}/embeddings",
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={"model": self._model, "input": texts},
            timeout=self._timeout,
        )
        resp.raise_for_status()
        data = resp.json()["data"]
        # The endpoint may not preserve input order; sort by returned index.
        ordered = sorted(data, key=lambda d: d["index"])
        return [d["embedding"] for d in ordered]


_TOKEN = re.compile(r"[a-z0-9]+")


class HashingEmbedder:
    """Deterministic hashed bag-of-words embedding. No network, no weights."""

    def __init__(self, dim: int = 512) -> None:
        self._dim = dim

    @property
    def name(self) -> str:
        return f"hashing-{self._dim}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self._dim
        for tok in _TOKEN.findall(text.lower()):
            h = int.from_bytes(hashlib.md5(tok.encode()).digest()[:4], "big")
            vec[h % self._dim] += 1.0
        return vec
