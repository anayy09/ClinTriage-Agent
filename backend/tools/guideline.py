"""guideline_retrieve: RAG over the guideline corpus.

Thin wrapper over the default Retriever (endpoint embedder + persisted index).
If the index has not been built yet (run: python -m backend.rag.ingest), it
returns an empty result rather than raising, so the agent degrades gracefully
and simply makes no cited pathway recommendation.
"""

from __future__ import annotations

from backend.models.tools import GuidelineRetrieveResult
from backend.rag.retriever import default_retriever


def guideline_retrieve(query: str, k: int = 4) -> GuidelineRetrieveResult:
    """Return the top-k guideline chunks for a query, with resolvable citations."""
    retriever = default_retriever()
    if retriever is None:
        return GuidelineRetrieveResult(chunks=[])
    return retriever.retrieve(query, k=k)
