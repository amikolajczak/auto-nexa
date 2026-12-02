# Auto Nexa

[![CI](https://github.com/amikolajczak/auto-nexa/actions/workflows/ci.yml/badge.svg)](https://github.com/amikolajczak/auto-nexa/actions/workflows/ci.yml)

Car marketplace (Otomoto-style) with an AI **copilot** orchestrated by **LangGraph**:

1. **Sell** — natural language → listing draft → ask for missing fields → publish form  
2. **Buy** — natural language → SQL filters applied immediately on the catalog  
3. **RAG** — FAQ / policy / listing guide → pgvector → answer with cited sources  

**Stack:** React (Vite) · FastAPI · PostgreSQL + pgvector · Redis · Docker Compose · Claude API (optional offline stub).

Photos default to **local disk** (S3-like object keys, served via `/api/media/...`). Optional MinIO/S3 with `STORAGE_BACKEND=s3` and `docker compose --profile s3`.

---

## Demo video

Watch a short walkthrough of buy / sell / FAQ flows:

[`docs/demo.mp4`](./docs/demo.mp4) · recording script: [`docs/DEMO_SCRIPT.md`](./docs/DEMO_SCRIPT.md)

---

## Architecture

```mermaid
flowchart LR
  browser[React]
  api[FastAPI]
  pg[(Postgres_pgvector)]
  storage[(Local_disk_or_S3)]
  redis[(Redis)]
  claude[Claude_API]
  browser --> api
  api --> pg
  api --> storage
  api --> redis
  api --> claude
```

```mermaid
flowchart TB
  msg[User_message]
  route[LangGraph_route_intent]
  msg --> route
  route -->|sell| sell[extract_ask_emit_draft]
  route -->|buy| buy[extract_emit_filters]
  route -->|rag| rag[retrieve_generate_validate]
  route -->|other| help[help]
```

### Data model

```mermaid
erDiagram
  users ||--o{ listings : owns
  listings ||--o{ listing_images : has
  documents ||--o{ document_chunks : "split into"

  users {
    int id PK
    string email UK
    string password_hash "bcrypt"
    bool is_admin
    string email_verify_token_hash "sha256, nullable"
    string password_reset_token_hash "sha256, nullable"
  }
  listings {
    int id PK
    int owner_id FK
    string make "catalog value"
    string model "catalog value"
    string generation "NULL: not catalogued"
    string fuel "CHECK: enum"
    int engine_capacity_cc "NULL iff electric"
    string vin "unique among active"
    date first_registration_date "NULL only for new cars"
    string status "active | closed"
    jsonb equipment
    timestamptz created_at
    timestamptz updated_at
  }
  listing_images {
    int id PK
    int listing_id FK
    string object_key "local disk or S3"
    bool is_primary
  }
  documents {
    int id PK
    string path UK "pl/terms.md"
    string language "pl | en"
    string content_hash "skip unchanged on reindex"
  }
  document_chunks {
    int id PK
    int document_id FK
    string language
    vector embedding "1024, HNSW"
    tsvector search_vector "generated, GIN"
  }
```

Integrity rules live in the database as well as the API: closed value sets, ranges and
cross-field rules are `CHECK` constraints, and NULL means "does not apply", never an unknown
value with a default ([ADR 0008](docs/decisions/0008-listing-integrity-null-and-check.md)).

---

## Quick start

```bash
cp .env.example .env
# optional: ANTHROPIC_API_KEY, EMBEDDING_API_KEY
docker compose up --build
```

| | |
|--|--|
| Web UI | http://localhost:5173 |
| API docs | http://localhost:8000/docs |
| Demo user | `demo@example.com` / `demo12345` |

Without an Anthropic key the copilot routes with **offline heuristics**; knowledge-base search always runs on a local embedding model (`multilingual-e5-large`, downloaded once, ~2.2 GB, see [ADR 0006](docs/decisions/0006-embedding-model-by-measurement.md)).

This is the development stack (`docker-compose.yml` + the auto-loaded
`docker-compose.override.yml`): source mounted with auto-reload, demo data, Vite dev server.

### Production-shaped run

```bash
# .env: APP_ENV=production, a random SECRET_KEY, SMTP settings, POSTGRES_PASSWORD,
# and CORS_ORIGINS containing the web origin (http://localhost:8080 by default)
docker compose -f docker-compose.yml up --build -d
```

Multi-stage images, the API as an unprivileged user, the frontend as static files behind
nginx on http://localhost:8080, and a one-off `release` job that runs migrations and the
incremental knowledge-base index before the API starts. No demo data, no exposed database.

More commands: [`docs/COMMANDS.md`](./docs/COMMANDS.md).

### Try these copilot prompts (UI language EN)

| Flow | Prompt |
|------|--------|
| Buy | `Looking to buy petrol, up to 100k, from 2020` |
| Sell | `Selling a Seat Altea 2012, 180k km, diesel, 19k` |
| FAQ | `How long do I have to edit a listing?` |

---

## Highlights for reviewers

- Full product surface: auth (JWT), listings CRUD, image upload, vehicle catalog, advanced filters & sort, PL/EN i18n  
- Copilot intents are **routed graphs**, not a single mega-prompt  
- Catalog-aware sell flow (makes / models / generations + enum resolution)  
- RAG over a small curated knowledge base with **source citations**  
- Honest offline path when LLM keys are missing  

---

## Storage

Postgres stores only image **metadata** (`object_key`). Bytes live on:

- **local** — volume under the API container, URL `http://localhost:8000/api/media/...` (default)  
- **s3** — MinIO/AWS via boto3 when `STORAGE_BACKEND=s3`

The frontend always receives a URL string.

---

## Retrieval quality

Knowledge-base search is measured on a labelled set of 40 paraphrased questions (one Polish
and one English per section of the knowledge base, plus off-topic questions) with
`python -m eval.retrieval`. Each design step was kept or rejected on these numbers:

| Configuration | hit@1 | recall@5 | MRR | Decision |
|---|---|---|---|---|
| Hash-seeded vectors (previous offline mode) | 0.08 | 0.43 | 0.19 | replaced |
| multilingual-e5-large, plain chunks | 0.75 | 0.95 | 0.83 | model kept ([ADR 0006](docs/decisions/0006-embedding-model-by-measurement.md)) |
| + "title > heading" context in chunk embeddings | **0.83** | **0.98** | **0.89** | **current** |
| + hybrid full-text search (RRF) | 0.70 | 0.95 | 0.78 | rejected ([ADR 0007](docs/decisions/0007-hybrid-search-measured-not-default.md)) |

Same-language scenario (the production path, since the question's language is detected,
[ADR 0005](docs/decisions/0005-localized-knowledge-base.md)). A calibrated distance cut-off
answers "not in the knowledge base" for off-topic questions. Raw results: `backend/eval/results/`.

---

## Tests & evals

```bash
cd backend
pip install -r requirements-dev.txt

# Database tests need a dedicated, empty database (seed data would skew assertions)
docker compose exec db createdb -U autocopilot autocopilot_test
export TEST_DATABASE_URL=postgresql+psycopg://autocopilot:autocopilot@localhost:5432/autocopilot_test
export TEST_REDIS_URL=redis://localhost:6379/15   # separate logical DB for rate-limit tests

pytest -q        # tests whose URL is not set are skipped
python -m eval.run
# EVAL_LIVE=1 python -m eval.run   # live Claude when key is set

# Retrieval quality (recall@k, MRR, latency) on a labelled PL/EN question set.
# Runs inside a rolled-back transaction against DATABASE_URL, so the index is not modified.
python -m eval.retrieval --save my-run   # writes eval/results/retrieval-my-run.json
```

Why tests use a real Postgres: [ADR 0002](docs/decisions/0002-test-against-real-postgres.md).

---

## API surface

| Method | Path | Notes |
|--------|------|-------|
| POST | `/api/auth/register`, `/api/auth/login` | JWT |
| GET/POST | `/api/listings` | filters + create |
| POST | `/api/listings/{id}/images` | multipart upload |
| POST | `/api/listings/{id}/images/presign` | presigned PUT (S3) |
| POST | `/api/copilot/turn` | LangGraph turn |
| POST | `/api/admin/reindex` | RAG ingest (admin only) |
| GET | `/health/live` | liveness (process up) |
| GET | `/health/ready` | readiness: db / storage / redis, 503 if any fails |

---

## Limitations (honest)

- No payments, P2P chat, Kubernetes, or marketplace scraping  
- Small curated knowledge corpus in Polish and English (`knowledge/pl/`, `knowledge/en/`, see [ADR 0005](docs/decisions/0005-localized-knowledge-base.md))  
- Offline heuristics instead of an LLM when no Anthropic key is configured  

---

## License

Portfolio / educational use.
