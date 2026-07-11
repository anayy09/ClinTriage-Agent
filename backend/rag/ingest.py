"""Chunk the guideline corpus by section, embed, and persist the index.

Chunking is by markdown section (## headings): each section is one retrievable
chunk, small enough to cite precisely and large enough to carry context. The
chunk_id is stable across rebuilds (file stem + section slug) so a citation
minted today still resolves after re-ingestion.

Run as a module:  python -m backend.rag.ingest
"""

from __future__ import annotations

import re
from pathlib import Path

from backend.config import get_settings
from backend.rag.embeddings import Embedder, EndpointEmbedder
from backend.rag.store import ChunkRecord, VectorStore

_GUIDELINES_DIR = Path(__file__).resolve().parents[2] / "data" / "guidelines"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def chunk_markdown(path: Path) -> list[ChunkRecord]:
    """Split one markdown file into per-section ChunkRecords.

    The document title (first '# ' heading) becomes the citation source. Each
    '## ' section becomes a chunk whose text is the heading plus its body.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    stem = path.stem

    title = stem
    for line in lines:
        if line.startswith("# "):
            title = line[2:].strip()
            break

    records: list[ChunkRecord] = []
    current_heading: str | None = None
    buffer: list[str] = []
    seen_slugs: set[str] = set()

    def flush() -> None:
        if current_heading is None:
            return
        body = "\n".join(buffer).strip()
        if not body and not current_heading:
            return
        base = _slug(current_heading)
        slug = base
        n = 1
        while slug in seen_slugs:  # guard against duplicate section titles
            n += 1
            slug = f"{base}-{n}"
        seen_slugs.add(slug)
        text = f"{current_heading}\n{body}".strip()
        records.append(ChunkRecord(source=title, chunk_id=f"{stem}#{slug}", text=text))

    for line in lines:
        if line.startswith("## "):
            flush()
            current_heading = line[3:].strip()
            buffer = []
        elif line.startswith("# "):
            continue  # document title, already captured
        else:
            buffer.append(line)
    flush()
    return records


def collect_corpus(guidelines_dir: Path = _GUIDELINES_DIR) -> list[ChunkRecord]:
    records: list[ChunkRecord] = []
    for path in sorted(guidelines_dir.glob("*.md")):
        if path.name == "SOURCES.md":
            continue
        records.extend(chunk_markdown(path))
    return records


def build_index(
    embedder: Embedder | None = None,
    guidelines_dir: Path = _GUIDELINES_DIR,
    out_path: str | Path | None = None,
) -> VectorStore:
    """Chunk, embed, and persist the corpus. Returns the built store."""
    settings = get_settings()
    embedder = embedder or EndpointEmbedder()
    out_path = out_path or settings.chroma_path

    records = collect_corpus(guidelines_dir)
    if not records:
        raise RuntimeError(f"No guideline chunks found under {guidelines_dir}")

    embeddings = embedder.embed([r.text for r in records])
    store = VectorStore.build(records, embeddings)
    store.save(out_path)
    return store


def main() -> None:
    store = build_index()
    print(f"Ingested {len(store)} chunks into {get_settings().chroma_path}")


if __name__ == "__main__":
    main()
