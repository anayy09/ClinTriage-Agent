"""Retriever: turn a query into cited guideline chunks.

Wraps a VectorStore and an Embedder. guideline_retrieve delegates to a lazily
built default retriever (endpoint embedder + the persisted index). Tests build
their own Retriever with a HashingEmbedder and a temporary store, so retrieval
logic is exercised without a network call.
"""

from __future__ import annotations

from functools import lru_cache

from backend.config import get_settings
from backend.models.tools import GuidelineChunk, GuidelineRetrieveResult
from backend.rag.embeddings import Embedder, EndpointEmbedder
from backend.rag.store import VectorStore


class Retriever:
    def __init__(self, store: VectorStore, embedder: Embedder) -> None:
        self._store = store
        self._embedder = embedder

    def retrieve(self, query: str, k: int = 4) -> GuidelineRetrieveResult:
        if not query.strip():
            return GuidelineRetrieveResult(chunks=[])
        (qvec,) = self._embedder.embed([query])
        hits = self._store.query(qvec, k=k)
        chunks = [
            GuidelineChunk(
                source=rec.source,
                chunk_id=rec.chunk_id,
                text=rec.text,
                relevance=score,
            )
            for rec, score in hits
        ]
        return GuidelineRetrieveResult(chunks=chunks)


@lru_cache
def default_retriever() -> Retriever | None:
    """Build the production retriever from settings, or None if not yet ingested."""
    settings = get_settings()
    if not VectorStore.exists(settings.chroma_path):
        return None
    return Retriever(VectorStore.load(settings.chroma_path), EndpointEmbedder())
