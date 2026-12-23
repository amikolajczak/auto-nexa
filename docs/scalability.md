# Scalability notes

What the current design handles, what breaks first as traffic grows, and what to change.
Numbers come from measurements in this repository (`eval/retrieval.py`, Docker on a laptop
CPU) unless marked as estimates.

## Where the time and memory go today

| Path | Cost per request | Bound by |
|---|---|---|
| Listing search (`GET /api/listings`) | a few ms; feed and filter queries use matching indexes (EXPLAIN-checked in tests) | PostgreSQL |
| Knowledge-base question | ~124 ms query embedding on CPU + vector search + answer generation | embedding model CPU, LLM latency |
| Copilot turn with an LLM | seconds, dominated by the model | LLM provider rate limits |
| Image upload | Pillow verification of ≤ 1 MB + one file write | disk / object storage |

Memory: each API process loads the embedding model (~1.6 GB RSS). That is why the image
runs one uvicorn worker per container and scales with replicas, not workers.

## 10× traffic

Fits the current architecture with configuration changes:

- **Run several API replicas behind a load balancer.** The API is stateless: sessions are
  JWTs, rate limits are in Redis, copilot conversations are in PostgreSQL (any replica can
  serve the next turn), and migrations
  plus reindexing run once in the `release` job rather than in every replica.
- **Move images to S3-compatible storage** (`STORAGE_BACKEND=s3`). The local-disk backend is
  per container and cannot be shared between replicas. Serve images from a CDN in front of
  the bucket rather than through `/api/media`.
- **Size the connection pool deliberately.** Each replica uses SQLAlchemy's default pool
  (5 + 10 overflow). Several replicas multiply that; put PgBouncer (transaction mode) in
  front of PostgreSQL before raising `max_connections`.
- **Rate-limit per user and per IP at the edge**, and keep the Redis fixed-window limiter
  for the copilot, which is the expensive endpoint.

## 100× traffic

The per-replica embedding model and the LLM become the constraints:

- **Separate embedding service.** Loading 1.6 GB of model into every API replica wastes
  memory and couples API scaling to model scaling. Serve embeddings from a dedicated
  service (batched, possibly GPU), or use the `api` embedding provider. Cache query
  embeddings in Redis keyed by `(model, normalised text)`; FAQ questions repeat a lot.
- **Async LLM path and streaming (done, [ADR 0011](decisions/0011-async-copilot-and-streamed-answers.md)).**
  A turn waiting on the model holds no worker thread, so copilot concurrency per replica is
  bounded by provider limits, not the thread pool; answers stream over SSE. CRUD stays
  synchronous, where the database is the limit. Next at this scale: more uvicorn workers per
  replica, and a reverse proxy with buffering off for `/api/copilot/turn/stream`.
- **LLM cost and limits.** The stable system prompts (instructions, field glossary, catalog)
  are already marked for prompt caching and the copilot runs on Haiku at under $0.0002 per
  message ([ADR 0009](decisions/0009-llm-contract-structured-outputs.md)). At this scale,
  skip classification for obvious follow-ups, and queue or shed load when the provider
  returns 429 (the API already maps it to 503 with `Retry-After`).
- **Conversation storage.** `copilot_messages` grows by two rows per turn. Reads are one
  index range per turn, so size is a storage and retention question, not a latency one: run
  the idle-thread purge on a schedule, and partition by month if retention must be long.
- **Keyset pagination for listings.** `OFFSET` scans and discards every skipped row, and the
  exact `count(*)` per page grows with the table. Paginate by `(created_at, id)`, which the
  feed index already matches, and report approximate totals.
- **Read replicas** for listing search and the knowledge index; writes stay on the primary.

## Retrieval at scale

The corpus is ~40 chunks per language, so today the planner (rightly) answers vector
queries from the language index plus a sort, not from HNSW.

- **Partial HNSW index per language** (`WHERE language = 'en'`) so the language filter is
  part of the index instead of being applied after the approximate search. Iterative scans
  (`hnsw.iterative_scan = strict_order`) are already enabled as the safety net.
- **Tune HNSW** (`m`, `ef_construction`, `hnsw.ef_search`) against the evaluation set as the
  corpus grows: recall@k for latency.
- **Reindex as a background job.** Reindexing is incremental and transactional; with many
  documents, run it from a queue (one job per changed document) instead of inside a
  request or the release job.
- **Re-measure hybrid search** once the corpus contains identifiers users type verbatim
  (ADR 0007 lists the conditions).

## What would not change

The integrity rules (CHECK constraints, unique active VIN), the per-language corpora and the
evaluation set stay valid at any of these scales; they are why the changes above can be made
and measured safely.
