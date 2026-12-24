# 0015. A lighter embedding model for small hosts, zero-padded to the same column

Status: Accepted · 2026-12-24

## Context

The demo is to run on one 2 GB instance (AWS t3.small, paid for with free-plan credits).
The default model, multilingual-e5-large ([ADR 0006](0006-embedding-model-by-measurement.md)),
needs about 1.6 GB of RAM on its own, so the API, Postgres and Redis would not fit beside it.
The deployment should keep vector search, not fall back to full-text search.

The vector column is `vector(1024)` (migration 008), sized for e5-large, and the API refuses to
start when the provider's dimension differs. paraphrase-multilingual-MiniLM-L12-v2, the
lightest multilingual model measured in ADR 0006, produces 384 dimensions.

## Options

1. **A migration that sizes the column from configuration.** The schema would then depend on
   the environment, and switching models would mean a migration on each deployment.
2. **An unsized `vector` column.** It takes any dimension, but pgvector cannot build an HNSW
   index on it.
3. **Pad the smaller model's vectors with zeros to 1024.** Zeros add nothing to dot products
   or norms, so cosine distances, and therefore rankings and thresholds, are exactly the
   model's own. The schema and the index stay the same for every model.

## Decision

Option 3. A local model with fewer dimensions than the column is wrapped in `ZeroPadded`. A
model with more dimensions is refused at startup. The model is chosen with
`EMBEDDING_LOCAL_MODEL`. e5-large remains the default, and MiniLM is the choice for small hosts.

Local models are padded to the column of migration 008, not to `EMBEDDING_DIMS`. That setting
sizes the api and hash providers only, and `.env` files from before ADR 0006 still say 1536. A
test covers this.

The padded dimension and the model's own dimension are both part of the ingest fingerprint,
so switching models re-embeds the knowledge base on the next start.

## Measurements

`python -m eval.retrieval` (40 questions, vector search) on the current corpus, CPU in the API
container. Raw results are in `backend/eval/results/retrieval-minilm-padded.json`.

| Model | Same language: hit@1 / recall@5 / MRR | Other language: hit@1 / recall@5 / MRR | Query latency (median) |
|---|---|---|---|
| e5-large (1024) | 0.85 / 0.975 / 0.89 | 0.65 / 0.975 / 0.78 | 170 ms |
| MiniLM padded to 1024 | 0.75 / 0.975 / 0.84 | 0.75 / 0.90 / 0.81 | 32 ms |

- **Padding is lossless.** The same MiniLM run padded to 1536 gave identical numbers.
- **MiniLM is slightly weaker.** It puts the right section first less often in the same
  language. Its recall@5, which is what the answer generator consumes, is the same. Across
  languages, two topics are missed in both directions.
- **The relevance cut-off is per model.** MiniLM's distances run much higher than e5's:
  answerable questions range from 0.18 to 0.81, and off-topic ones from 0.64 to 0.88. At 0.70
  it keeps 37/40 answerable questions and rejects 5/6 off-topic ones. e5's 0.20 keeps 39/40.
  With an LLM, the "say you don't know" instruction remains the second guard.
- **Memory.** These were measured on the production images with MiniLM (compose project
  `auto-nexa-e2e`, after five knowledge questions):

  | Container | RAM |
  |---|---|
  | API | 915 MiB, with the model loaded |
  | Postgres | 43 MiB |
  | Redis and nginx | 11 MiB together |

  The whole stack takes about 970 MiB, which leaves about 1 GB of a 2 GB host free.

## Consequences

- A 2 GB host runs real multilingual vector search. The price is a lower hit@1 and three
  answerable questions out of 40 rejected as off-topic.
- The schema does not depend on the model. A host with more memory switches back to e5-large
  by changing one variable, and the next start re-embeds the knowledge base.
- Padding wastes storage: 1024 floats are stored where 384 would do. For a knowledge base of
  this size the cost is a few hundred kilobytes.
