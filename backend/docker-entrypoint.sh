#!/usr/bin/env sh
set -e

# Build the guideline vector index if it is not already present. Tolerated to
# fail (for example if the embedding endpoint is unreachable) so the API still
# starts; guideline_retrieve then returns empty until the index is built.
if [ ! -f "${CHROMA_PATH:-./data/index}/vectors.npy" ]; then
  echo "Building guideline index..."
  python -m backend.rag.ingest || echo "Ingestion skipped (endpoint unreachable); retrieval will be empty."
fi

# Bind the port the host assigns ($PORT on Render / Fly / Heroku-style PaaS),
# falling back to 8000 for local Docker and docker-compose.
exec uvicorn backend.api.main:app --host 0.0.0.0 --port "${PORT:-8000}"
