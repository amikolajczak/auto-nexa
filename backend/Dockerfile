# syntax=docker/dockerfile:1
# Build context: repository root (the image needs knowledge/ and scripts/ as well as backend/).

# --- dependencies: compilers stay in this stage only --------------------------------------
FROM python:3.12-slim AS deps
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# --- runtime ---------------------------------------------------------------------------------
FROM python:3.12-slim AS runtime
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONPATH=/app \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    KNOWLEDGE_DIR=/app/knowledge \
    LOCAL_STORAGE_DIR=/data/uploads \
    EMBEDDING_CACHE_DIR=/data/models
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /data/uploads /data/models \
    && chown -R app:app /data
COPY --from=deps /opt/venv /opt/venv
WORKDIR /app
COPY --chown=app:app backend/alembic.ini ./
COPY --chown=app:app backend/alembic ./alembic
COPY --chown=app:app backend/app ./app
COPY --chown=app:app knowledge ./knowledge
COPY --chown=app:app scripts ./scripts
# Demo listing photos (assets/seed_cars/CREDITS.md); the seed copies them into storage.
COPY --chown=app:app assets/seed_cars ./assets/seed_cars
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=300s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health/ready', timeout=4)"]
# One worker per container: each worker loads the embedding model (~1.6 GB RAM).
# Scale out with more containers rather than more workers.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
