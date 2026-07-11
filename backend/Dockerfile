# Backend API image. Python 3.12 (stable wheels for the whole stack; the code
# needs 3.11+ for StrEnum).
FROM python:3.12-slim

WORKDIR /app

# System deps kept minimal; all Python deps ship as wheels.
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY data ./data
COPY scripts ./scripts

# On boot, build the guideline index (needs the embedding endpoint; tolerated to
# fail so the API still serves with empty retrieval), then start the API.
COPY backend/docker-entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
