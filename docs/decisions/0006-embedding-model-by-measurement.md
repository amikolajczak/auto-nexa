# 0006. Local multilingual-e5-large embeddings, chosen by measurement

Status: Accepted · 2026-12-02

## Context

Without an API key, the knowledge base was embedded with hash-seeded random vectors, so
offline retrieval was chance level. The project should work fully offline, the corpus is
Polish and English (ADR 0005) and questions may be asked in the other language than the
corpus, so the model must be multilingual. The API image must stay free of PyTorch.

## Options

Candidates were the multilingual models runnable through fastembed (ONNX on CPU).
Stronger models such as bge-m3 or jina-embeddings-v3 are not available there and would
need PyTorch or a separate model server. Hosted embedding APIs remain available as the
`api` provider but need a key, which the offline demo cannot assume.

Measured with `python -m eval.retrieval` (40 paraphrased questions, one Polish and one
English per knowledge-base section; current heading-based chunking; vector search only;
CPU inside the API container):

| Model | Dims | Same language: hit@1 / recall@5 / MRR | Other language: hit@1 / recall@5 / MRR | Query latency (median) | Peak RSS | Download |
|---|---|---|---|---|---|---|
| hash (previous) | 1536 | 0.08 / 0.43 / 0.19 | 0.03 / 0.25 / 0.09 | 56 ms | – | – |
| paraphrase-multilingual-MiniLM-L12-v2 | 384 | 0.68 / 0.85 / 0.75 | 0.68 / 0.85 / 0.74 | 18 ms | 0.67 GB | 0.22 GB |
| paraphrase-multilingual-mpnet-base-v2 | 768 | 0.60 / 0.88 / 0.71 | 0.60 / 0.88 / 0.69 | 43 ms | – | 1.0 GB |
| **multilingual-e5-large** | 1024 | **0.75 / 0.95 / 0.83** | **0.68 / 0.93 / 0.78** | 124 ms | 1.56 GB | 2.24 GB |

Raw results: `backend/eval/results/retrieval-*.json`.

## Decision

`intfloat/multilingual-e5-large` is the default (`EMBEDDING_PROVIDER=local`), with the
`query:` / `passage:` prefixes the model was trained with.

- mpnet is dominated by MiniLM (slower, larger, lower hit@1).
- e5-large has the best recall@5 in both scenarios, which is what the answer generator
  consumes (the top 4 chunks are passed as context).
- Its costs are acceptable for this application: 124 ms per query is small next to an LLM
  answer that takes seconds, and the 2.2 GB download happens once into a Docker volume.

The column dimension (1024) is fixed by migration 008. At startup the API compares it with
the provider's dimension and refuses to run on a mismatch, so changing the model is an
explicit migration rather than a runtime error on the first write.

## Consequences

- Offline retrieval goes from chance level to recall@5 of 0.95.
- The API needs ~1.6 GB of RAM for the model, and the first start downloads 2.2 GB, so the
  Compose healthcheck allows 5 minutes of start-up time. The model is loaded once at startup.
- Changing models invalidates all stored vectors: a migration resizes the column and the
  knowledge base is reindexed.
- The difference between e5-large and MiniLM is 3–4 questions out of 40. The direction is
  clear, but it is not statistically strong. The comparison is re-run once hybrid search
  exists; if MiniLM with hybrid search matches e5-large, a new ADR switches to the lighter model.
- Best-match distances of in-scope and out-of-scope questions overlap for every model, so
  a distance threshold alone cannot reject off-topic questions; this feeds the threshold design.

## Follow-up measurements (same PR)

- **Contextual chunk embeddings** ("title > heading" + text) improved e5-large to
  same-language hit@1 0.825, recall@5 0.975, MRR 0.886. MiniLM with the same chunking
  reached 0.750 / 0.950 / 0.830. The re-run condition above (MiniLM with hybrid search
  matching e5-large) was not met: hybrid search lowered both models (ADR 0007), so
  e5-large stays the default.
- **Relevance threshold.** With contextual chunks, answerable questions have a best-match
  distance up to 0.19 (one outlier at 0.227), off-topic questions 0.198–0.26. The cut-off
  for e5-large is 0.20: it keeps 39/40 answerable questions and rejects 5/6 off-topic ones.
  It is stored per model next to the dimension (distances are not comparable across
  models) and can be overridden with `RETRIEVAL_MAX_DISTANCE`. Only 6 off-topic questions
  back this calibration, so it is a coarse guard; with an LLM, the "say you don't know"
  instruction is the second one. Re-run `threshold_sweep` after changing the model or corpus.
