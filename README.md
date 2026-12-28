# Auto Nexa

[![CI](https://github.com/amikolajczak/auto-nexa/actions/workflows/ci.yml/badge.svg)](https://github.com/amikolajczak/auto-nexa/actions/workflows/ci.yml)

A used-car marketplace with a conversational copilot. Sellers describe a car in plain
language and get a structured listing draft; buyers describe what they want and get search
filters applied; signed-in users can ask questions answered from the site's FAQ, guide and
terms, with numbered citations, in Polish or English. The copilot only prepares drafts and
filters: a listing is published by the seller, after they review the form.

**Stack:** FastAPI · SQLAlchemy 2 · PostgreSQL 16 + pgvector · Redis · LangGraph · React
(Vite, TypeScript) · Docker Compose. With an API key, Claude Haiku 5.5 classifies messages,
extracts facts and answers through schema-validated structured outputs; without one the
copilot runs the same contract on local heuristics. Embeddings are always local.

**Live demo:** https://auto-nexa.duckdns.org. Register with your email address, confirm it
through the link you receive, and open the Copilot. The copilot runs on Claude Haiku 5.5 under
a monthly spend limit. The site runs on one 2 GB EC2 instance
([`docs/DEPLOY_AWS.md`](./docs/DEPLOY_AWS.md)), paid for with AWS free-plan credits, so it
stays up only while they last.

## What to look at

| Area | What is in the repository | Where |
|---|---|---|
| Design decisions | Fourteen ADRs: the problem, the options considered, the choice and its costs, including choices that were measured and rejected | [Design decisions](#design-decisions), [`docs/decisions/`](docs/decisions/) |
| Retrieval | Separate Polish and English corpora; the embedding model and chunk format chosen on a 40-question eval (hit@1 0.08 → 0.85); hybrid search implemented, measured worse and kept off | [Retrieval quality](#retrieval-quality), ADRs [0005](docs/decisions/0005-localized-knowledge-base.md)–[0007](docs/decisions/0007-hybrid-search-measured-not-default.md) |
| LLM contract | Four typed operations over structured outputs, no JSON parsed from text, refusals and malformed output as explicit errors; a 49-case eval with multi-turn, correction and injection slices (Haiku 49/49 in each of 3 runs), and a whole-conversation eval through the production turn that found two defects the single-turn eval missed (Haiku 12, 12 and 11 of 12 in the latest runs) | [Copilot quality](#copilot-quality), [ADR 0009](docs/decisions/0009-llm-contract-structured-outputs.md) |
| Data model | NULL means "does not apply", rules spanning fields are CHECK constraints in PostgreSQL, one active listing per VIN as a partial unique index; conversations stored server-side | [Data model](#data-model), ADRs [0008](docs/decisions/0008-listing-integrity-null-and-check.md), [0010](docs/decisions/0010-server-side-copilot-conversations.md) |
| Scalability | Stateless API, async model path with streamed answers, and what changes at 10× and 100× traffic, with measured costs per request | [`docs/scalability.md`](docs/scalability.md), [ADR 0011](docs/decisions/0011-async-copilot-and-streamed-answers.md) |
| Testing | Database tests against real PostgreSQL + pgvector; eval thresholds as a required CI check; Playwright end-to-end tests against the production images | [Quality gate](#quality-gate), [Development](#development) |

---

## Quick start

```bash
cp .env.example .env
docker compose up --build
```

| | |
|--|--|
| Web UI | http://localhost:5173 |
| API docs (OpenAPI) | http://localhost:8000/docs |
| Demo user | `demo@example.com` / `demo12345` (local default; set `DEMO_PASSWORD` to change it, required in production) |

The first start downloads the embedding model (~2.2 GB) into a Docker volume. This is the
development stack: `docker-compose.yml` plus the auto-loaded `docker-compose.override.yml`
(source mounted with reload, demo data, Vite dev server).

Copilot prompts to try (English UI):

| Flow | Prompt |
|------|--------|
| Buy | `Looking to buy petrol, up to 100k, from 2020` |
| Sell | `Selling a Seat Altea 2012, 180k km, diesel, 19k` |
| Knowledge base | `How long do I have to edit a listing?` |

### Production-shaped run

```bash
# .env: APP_ENV=production, a random SECRET_KEY, SMTP settings, POSTGRES_PASSWORD,
# and CORS_ORIGINS containing the web origin (http://localhost:8080 by default)
docker compose -f docker-compose.yml up --build -d
```

Multi-stage images, the API as an unprivileged user, the frontend as static files behind
nginx on port 8080, and a one-off `release` job that runs migrations and the incremental
knowledge-base index before the API starts. The API refuses to start in production with
placeholder secrets. More commands: [`docs/COMMANDS.md`](./docs/COMMANDS.md).

To deploy, CI publishes both images to GitHub Container Registry after each green run on
main. [`docs/DEPLOY_AWS.md`](./docs/DEPLOY_AWS.md) runs them on one 2 GB EC2 instance behind
Caddy (HTTPS), with MiniLM embeddings to fit the memory
([ADR 0015](docs/decisions/0015-lighter-embedding-model-zero-padded.md)).

---

## Architecture

```mermaid
flowchart LR
  browser["React SPA"] --> api["FastAPI"]
  api --> pg[("PostgreSQL + pgvector")]
  api --> redis[("Redis: rate limits")]
  api --> storage[("Images: local disk or S3")]
  api --> model["Embedding model (local, ONNX)"]
  api -.->|optional| claude["Claude API"]
```

Each copilot message runs through one LangGraph graph, compiled once per process. The API
loads the thread's recent turns from the database and stores the turn once it completes
([ADR 0010](docs/decisions/0010-server-side-copilot-conversations.md)); every model step
returns a typed result ([ADR 0009](docs/decisions/0009-llm-contract-structured-outputs.md)),
and follow-up questions are written by code, not the model.

```mermaid
flowchart TB
  msg["User message + stored history"] --> lang["Detect language (PL / EN / other)"]
  lang -->|other language| notice["Supported-languages notice"]
  lang --> route["Classify intent (typed)"]
  route -->|sell| sell["Extract listing facts, merge draft, ask for the next missing field"]
  route -->|buy| buy["Extract search filters"]
  route -->|knowledge| retrieve["Retrieve from the question's language corpus"]
  retrieve --> generate["Answer from passages, or 'not in the knowledge base'"]
  generate --> cite["Validate [n] citations"]
  route -->|other| help["Help message"]
```

### Data model

```mermaid
erDiagram
  users ||--o{ listings : owns
  users ||--o{ copilot_threads : owns
  copilot_threads ||--o{ copilot_messages : contains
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
  copilot_threads {
    uuid id PK "issued by the server"
    int user_id FK
    timestamptz updated_at "purge after idle days"
  }
  copilot_messages {
    bigint id PK
    uuid thread_id FK "index (thread_id, id)"
    string role "CHECK: user | assistant"
    text content
  }
```

---

## Design decisions

Each significant decision is recorded as an ADR in [`docs/decisions/`](docs/decisions/):
the problem, the options considered, the choice and its costs.

| Area | Decision | ADR |
|---|---|---|
| Testing | Database tests run against real PostgreSQL + pgvector, schema built by Alembic, per-test rollback | [0002](docs/decisions/0002-test-against-real-postgres.md) |
| Security | One-time links are delivered only by email, never in API responses | [0003](docs/decisions/0003-one-time-links-out-of-band-only.md) |
| Security | Operational endpoints require an admin role, granted only from the CLI | [0004](docs/decisions/0004-admin-authorization-role-flag.md) |
| Retrieval | Separate Polish and English corpora; answers follow the question's language | [0005](docs/decisions/0005-localized-knowledge-base.md) |
| Retrieval | Local multilingual-e5-large embeddings, chosen by measurement | [0006](docs/decisions/0006-embedding-model-by-measurement.md) |
| Retrieval | Hybrid full-text + vector search implemented but off: it measured worse | [0007](docs/decisions/0007-hybrid-search-measured-not-default.md) |
| Data model | NULL means "does not apply"; integrity rules are CHECK constraints in the database | [0008](docs/decisions/0008-listing-integrity-null-and-check.md) |
| LLM contract | Four typed operations over structured outputs; no JSON parsed from text; Haiku chosen by measurement | [0009](docs/decisions/0009-llm-contract-structured-outputs.md) |
| Copilot state | Conversations stored server-side in own tables, not sent by the client | [0010](docs/decisions/0010-server-side-copilot-conversations.md) |
| Runtime | Async model path; knowledge-base answers streamed over SSE; CRUD stays sync | [0011](docs/decisions/0011-async-copilot-and-streamed-answers.md) |
| API contract | Errors and messages carry stable codes; the UI translates them, a test keeps both dictionaries complete | [0012](docs/decisions/0012-coded-api-errors-translated-in-the-ui.md) |
| Email | Sent in the language of the request that triggers it; no stored preference needed | [0013](docs/decisions/0013-emails-in-the-language-of-the-request.md) |
| Copilot search | A buy turn refines the search the client sends instead of replacing it | [0014](docs/decisions/0014-copilot-refines-the-current-search.md) |
| Retrieval | Small hosts run MiniLM, zero-padded to the same vector column: same schema, measured trade-off | [0015](docs/decisions/0015-lighter-embedding-model-zero-padded.md) |

How the system would change at 10× and 100× traffic: [`docs/scalability.md`](docs/scalability.md).

---

## Retrieval quality

Measured with `python -m eval.retrieval` on 40 paraphrased questions (one Polish and one
English per knowledge-base section) plus off-topic questions:

| Configuration | hit@1 | recall@5 | MRR | Outcome |
|---|---|---|---|---|
| Hash-seeded vectors (original offline mode) | 0.08 | 0.43 | 0.19 | replaced |
| multilingual-e5-large, plain chunks | 0.75 | 0.95 | 0.83 | model kept |
| + "title > heading" context in chunk embeddings | 0.83 | 0.98 | 0.89 | kept |
| + hybrid full-text search (RRF) | 0.70 | 0.95 | 0.78 | rejected |
| current knowledge base | **0.85** | **0.98** | **0.89** | — |

Same-language scenario, the production path. A per-model distance cut-off makes the
copilot answer "not in the knowledge base" for off-topic questions instead of quoting an
unrelated passage. Raw results: [`backend/eval/results/`](backend/eval/results/).

## Copilot quality

Measured with `python -m eval.copilot` on 49 cases: Polish and English, all four intents,
follow-ups that need the conversation history, a prompt-injection attempt and messages that
state nothing. Harder cases are tagged and reported as slices:

- **correction**: the user corrects a fact, in a follow-up or within one message;
- **long**: conversations of six to ten turns, including replies to questions asked more
  turns ago than the model sees;
- **switch**: a knowledge question in the middle of a listing, resuming after it, switching
  from selling to buying;
- **distractor**: numbers that are not listing facts (a purchase price, "no price yet").

A case passes when the intent is right, every expected fact matches and nothing unstated
is invented.

| Model | Cases passed | Multi-turn | Corrections | Intent accuracy | Fact recall | Invented facts | Cost of the run |
|---|---|---|---|---|---|---|---|
| Offline heuristics | 19 / 49 | 9 / 16 | 3 / 6 | 0.74 | 0.53 | 2 cases | – |
| Claude Haiku 5.5, 3 runs | **49 / 49** every run | **16 / 16** | **6 / 6** | **1.00** | **1.00** | **0** | $0.006 per run |

Live answers vary between runs, so the live eval runs several times (`--runs N`) and reports
the mean and, per case, how many runs it passed. Before the last change, two cases passed in
one run and failed in the next:

- **a generation guessed from the year** for a Ford Focus from 2018, a year in which two
  generations overlap;
- `offer_type: sale` read from "I want to sell". That is stated, not invented, and the case
  now allows it.

The first fix described `generation` as "only if the user named it, never from the year".
Single-turn cases then passed 48 of 48 five times. The conversation eval caught a
regression: the model now also dropped generations the user did name ("Golf VII", "serii 3
F30"), and 3 of 12 conversations failed. The final version asks for the generation "in any
form ('VII', 'F30', 'Mk7')". Code also fills in a generation code that the message names
when the extraction left it out, as it already did for make and model. A single-turn case
that answers the copilot's question with just "VII" now guards against the regression.

The first live run of the harder cases passed 44 of 46. One failure was a real misroute
("thanks, that's all" after a finished draft was not classified as `other`), fixed in the
intent description. The other was a case that did not allow facts implied by the conversation.
Raw reports: [`backend/eval/results/`](backend/eval/results/); see
[ADR 0009](docs/decisions/0009-llm-contract-structured-outputs.md).

### Whole conversations

`python -m eval.copilot` scores single model calls given a written history. `python -m
eval.conversations` runs 12 scripted conversations (38 turns, Polish and English) through the
same turn function the API uses: the history comes from the stored thread, the graph merges
the draft, and the draft goes back with the next message the way the form sends it. A
conversation passes when every turn is routed correctly, knowledge answers cite a source, the
final draft or filters hold exactly the stated facts, and the copilot asks for the right field
next.

| Model | Conversations passed | Turn intent accuracy | Final fact recall | With invented facts | Cost of the run |
|---|---|---|---|---|---|
| Offline heuristics | 0 / 12 | 0.74 | 0.30 | 0 | – |
| Claude Haiku 5.5, first run | 10 / 12 | 1.00 | 0.97 | 1 | $0.008 |
| Claude Haiku 5.5, current, 3 runs | **12, 12, 11** | **1.00** | **1.00** | 1 run of 3 | $0.007 per run |

The one failure in the current runs is `seller_type: private`, invented in one run of three
for a seller who did not say whether they are a private person or a company.

The first run found two defects that the single-turn eval missed:

- **A search refined over several turns lost its earlier criteria.** Each turn returned only
  the filters stated in that message, and the UI replaced the search with them. Fixed in
  code: the client sends its current search and a buy turn refines it
  ([ADR 0014](docs/decisions/0014-copilot-refines-the-current-search.md)).
- **A purchase price was taken for the asking price.** "I paid 52,000 for it" became the price
  of the listing. It happened in one of two runs. Fixed in the extraction contract: `price` is
  described as the price asked now, "not what they paid for it". Two single-turn cases with
  only a purchase price were added and have passed in every live run since.

**Errors like these can still happen.** A language model does not answer the same way every
time, and an eval only measures how often it goes wrong. For that reason the copilot never
acts on its own:

- it fills in the sell form, and the listing is created only when the user has reviewed
  every field and clicked "Publish listing";
- it sets the search filters, which the user can see and change in the search form.

A fact the model got wrong, such as an invented seller type, is visible in the form before
anything is saved.

### Quality gate

Minimum scores live in [`backend/eval/thresholds.json`](backend/eval/thresholds.json), set
just under the measurements above. Every pull request runs the retrieval eval with the
production embedding model and the offline copilot and conversation evals, and fails if a score drops below
its minimum. The live eval against Claude costs money, so it runs only when started by hand
(Actions → "Eval (live LLM)"), with its own, stricter thresholds.

---

## Development

```bash
cd backend
pip install -r requirements-dev.txt

# Database tests need a dedicated, empty database (seed data would skew assertions)
docker compose exec db createdb -U autocopilot autocopilot_test
export TEST_DATABASE_URL=postgresql+psycopg://autocopilot:autocopilot@localhost:5432/autocopilot_test
export TEST_REDIS_URL=redis://localhost:6379/15

ruff check . ../scripts && mypy app tests eval
pytest -q                                   # tests whose database URL is unset are skipped
python -m eval.retrieval --check            # retrieval metrics, in a rolled-back transaction
python -m eval.copilot --check              # copilot contract, offline; --live calls the API (costs money)
python -m eval.conversations --check        # whole conversations, offline; --live as above

cd ../frontend && npm ci && npm run typecheck && npm run lint && npm test && npm run build
```

CI runs all of the above on every pull request (the evals with `--check`), plus a build of
both production images and the end-to-end tests: Playwright drives the production images,
started with [`docker-compose.e2e.yml`](docker-compose.e2e.yml), through sign-up, search,
the copilot (buy filters and a cited knowledge-base answer, over the streamed endpoint),
publishing a car described to the copilot through the sell form, and closing a listing ([commands](docs/COMMANDS.md#end-to-end-tests-playwright));
`main` accepts changes only through pull requests with passing checks.

### API surface

| Method | Path | Notes |
|--------|------|-------|
| POST | `/api/auth/register`, `/api/auth/login` | JWT; email verification outside demo mode |
| GET | `/api/listings` | filters, sorting, paging |
| POST / PATCH / DELETE | `/api/listings[/{id}]` | owner only; validated as a whole listing |
| POST | `/api/listings/{id}/images` | multipart; type detected from the bytes |
| POST | `/api/copilot/turn/stream` | one copilot turn as Server-Sent Events (`delta`, `done`, `error`); used by the UI |
| POST | `/api/copilot/turn` | the same turn as one JSON response; signed-in users; continues `thread_id` |
| POST | `/api/admin/reindex` | admin only |
| GET | `/health/live`, `/health/ready` | readiness returns 503 when a dependency fails |

Errors are `{"detail": "English text", "code": "stable_code"}`; validation errors are
FastAPI's 422 list, with the code in each issue's `type` ([ADR 0012](docs/decisions/0012-coded-api-errors-translated-in-the-ui.md)).

---

## Known limitations

- The copilot eval set (49 cases) is passed in full by Haiku, so it catches regressions but
  cannot rank stronger models. The conversation eval is small (12 conversations), so it
  finds defects rather than ranking models.
- A few runs separate unstable cases from failing ones, but they are not a statistical
  test. The model's sampling cannot be fixed: Haiku 5.5 rejects a non-default temperature.
  The copilot therefore only prepares drafts and filters, and every listing is published by
  the user after reviewing the form.
- The listing draft is still sent by the client, because the user edits it in the form
  between turns.
- The knowledge base is small (five documents per language); metric differences of a few
  questions are directional, not statistically strong.

## Out of scope by design

- **Buyer-seller messaging.** A listing shows the seller's first name and phone number as a
  `tel:` link, taken from the account rather than typed into the listing. Many sellers do
  not read messages on portals or by email, but they do answer the phone.
- **Payments.** A used car is paid for after the buyer has seen it in person and agreed the
  price with the seller, so the marketplace takes no part in the transaction.

## License

[MIT](LICENSE)
