"""A minimal persisted vector store: L2-normalized vectors + brute-force cosine.

Deliberately not Chroma. The guideline corpus is small (dozens of chunks), so an
exact brute-force search over a numpy matrix is both faster to load and far
lighter in dependencies than an ANN database, and it keeps the whole index in
two transparent files. Swap in Chroma or pgvector here if the corpus grows;
guideline_retrieve depends only on the query() contract, not the storage.

On-disk layout under the index directory:
  vectors.npy  float32 array, shape (n_chunks, dim), already L2-normalized
  meta.json    list of {source, chunk_id, text}, aligned row-for-row
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

_VECTORS_FILE = "vectors.npy"
_META_FILE = "meta.json"


@dataclass
class ChunkRecord:
    source: str
    chunk_id: str
    text: str


def _normalize(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0  # avoid divide-by-zero for empty vectors
    return (matrix / norms).astype(np.float32)


class VectorStore:
    def __init__(self, vectors: np.ndarray, records: list[ChunkRecord]) -> None:
        if vectors.shape[0] != len(records):
            raise ValueError("vectors and records length mismatch")
        self._vectors = vectors
        self._records = records

    def __len__(self) -> int:
        return len(self._records)

    @classmethod
    def build(cls, records: list[ChunkRecord], embeddings: list[list[float]]) -> VectorStore:
        matrix = _normalize(np.asarray(embeddings, dtype=np.float32))
        return cls(matrix, list(records))

    def save(self, path: str | Path) -> None:
        d = Path(path)
        d.mkdir(parents=True, exist_ok=True)
        np.save(d / _VECTORS_FILE, self._vectors)
        (d / _META_FILE).write_text(
            json.dumps([r.__dict__ for r in self._records], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @staticmethod
    def exists(path: str | Path) -> bool:
        d = Path(path)
        return (d / _VECTORS_FILE).exists() and (d / _META_FILE).exists()

    @classmethod
    def load(cls, path: str | Path) -> VectorStore:
        d = Path(path)
        vectors = np.load(d / _VECTORS_FILE)
        meta = json.loads((d / _META_FILE).read_text(encoding="utf-8"))
        records = [ChunkRecord(**m) for m in meta]
        return cls(vectors, records)

    def query(self, embedding: list[float], k: int = 4) -> list[tuple[ChunkRecord, float]]:
        """Return the top-k records by cosine similarity, most similar first."""
        if len(self._records) == 0:
            return []
        q = np.asarray(embedding, dtype=np.float32)
        norm = np.linalg.norm(q)
        if norm > 0:
            q = q / norm
        scores = self._vectors @ q
        k = max(1, min(k, len(self._records)))
        top = np.argsort(-scores)[:k]
        return [(self._records[i], float(scores[i])) for i in top]
