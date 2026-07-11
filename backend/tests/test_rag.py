"""Phase 3 exit: on-topic retrieval with resolvable citations.

The core retrieval test is hermetic: it embeds the real guideline corpus with
the deterministic HashingEmbedder (lexical overlap, no network) and asserts that
a sepsis query returns the sepsis chunk with a citation that resolves back into
the corpus. A separate live test exercises the real endpoint embedder and skips
cleanly when the endpoint is unreachable.
"""

from __future__ import annotations

import os

import httpx
import pytest

from backend.rag.embeddings import HashingEmbedder
from backend.rag.ingest import chunk_markdown, collect_corpus
from backend.rag.retriever import Retriever
from backend.rag.store import VectorStore
from backend.tools.guideline import guideline_retrieve

_GUIDELINES = os.path.join("data", "guidelines")


def _hermetic_retriever() -> Retriever:
    records = collect_corpus()
    store = VectorStore.build(records, HashingEmbedder().embed([r.text for r in records]))
    return Retriever(store, HashingEmbedder())


def test_corpus_chunking_produces_resolvable_ids():
    records = collect_corpus()
    assert len(records) >= 8  # four docs, multiple sections each
    ids = [r.chunk_id for r in records]
    assert len(ids) == len(set(ids))  # chunk ids are unique
    assert all("#" in cid for cid in ids)  # file#section form
    assert any(cid.startswith("sepsis_pathway#") for cid in ids)


def test_chunk_source_is_document_title():
    from pathlib import Path

    records = chunk_markdown(Path(_GUIDELINES) / "sepsis_pathway.md")
    assert all(r.source == "Sepsis recognition and initial response (adult)" for r in records)


def test_retrieval_is_on_topic_and_cited():
    retriever = _hermetic_retriever()
    result = retriever.retrieve("sepsis high risk criteria adult", k=3)
    assert len(result.chunks) == 3
    top = result.chunks[0]
    assert top.chunk_id.startswith("sepsis_pathway#")
    # Citation resolves: the returned chunk_id exists in the corpus.
    corpus_ids = {r.chunk_id for r in collect_corpus()}
    assert top.chunk_id in corpus_ids
    assert top.relevance is not None and top.relevance > 0


def test_retrieval_distinguishes_topics():
    retriever = _hermetic_retriever()
    news2 = retriever.retrieve("NEWS2 aggregate score risk band response", k=1).chunks[0]
    assert news2.chunk_id.startswith("news2_guidance#")


def test_store_save_load_round_trip(tmp_path):
    records = collect_corpus()
    store = VectorStore.build(records, HashingEmbedder().embed([r.text for r in records]))
    store.save(tmp_path)
    assert VectorStore.exists(tmp_path)
    reloaded = VectorStore.load(tmp_path)
    assert len(reloaded) == len(store)


def test_empty_query_returns_no_chunks():
    assert _hermetic_retriever().retrieve("   ", k=4).chunks == []


@pytest.mark.skipif(
    os.environ.get("RUN_LIVE_TESTS") != "1",
    reason="live endpoint test; set RUN_LIVE_TESTS=1 to run",
)
def test_live_endpoint_retrieval():
    # Requires a built index (python -m backend.rag.ingest) and a reachable endpoint.
    try:
        result = guideline_retrieve("sepsis red flags adult", k=3)
    except httpx.HTTPError as e:
        pytest.skip(f"endpoint unreachable: {e}")
    assert len(result.chunks) >= 1
    assert any("sepsis" in c.chunk_id for c in result.chunks)
