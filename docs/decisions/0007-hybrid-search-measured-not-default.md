# 0007. Hybrid search is implemented but not the default: it measured worse

Status: Accepted · 2026-12-02

## Context

Combining vector search with full-text search (BM25-style ranking) through Reciprocal Rank
Fusion is a common recommendation for retrieval-augmented generation. Full-text search
catches exact identifiers and rare terms that embeddings blur; embeddings catch paraphrases
that share no words with the text. The plan for this project assumed hybrid search would
become the default.

The knowledge base has ~20 short sections per language. PostgreSQL has stemming for
English but no built-in Polish configuration, so Polish full-text search runs on unaccented
surface forms without inflection handling (migration 010).

## Options

1. **Vector search only** (multilingual-e5-large, contextual chunk embeddings).
2. **Hybrid search**: the top 20 of each list fused with RRF (k = 60), equal weights.
3. **Weighted or gated hybrid**: down-weight full-text, or use it only for queries with
   identifiers or numbers.

## Measurement

`python -m eval.retrieval --mode …` on the labelled set (40 questions, recall@5):

| Mode | Same language: hit@1 / recall@5 / MRR | Other language: hit@1 / recall@5 / MRR |
|---|---|---|
| **vector** (e5-large) | **0.825 / 0.975 / 0.886** | **0.650 / 0.975 / 0.781** |
| hybrid (e5-large + full-text) | 0.700 / 0.950 / 0.784 | 0.375 / 0.775 / 0.529 |
| full-text only | 0.475 / 0.750 / 0.579 | 0.025 / 0.150 / 0.064 |

MiniLM showed the same pattern (vector 0.750 / 0.950 / 0.830, hybrid 0.700 / 0.925 / 0.764).

Full-text ranking on short chunks rewards frequent domain words ("listing", "ogłoszenie"),
misses Polish inflections, and finds nothing useful when the question and the corpus differ
in language. RRF then promotes those weak candidates above good vector matches.

## Decision

Option 1. `RETRIEVAL_MODE` defaults to `vector`; `hybrid` and `fulltext` stay available
behind the same function and are covered by tests and by the evaluation.

Option 3 was not pursued. Tuning fusion weights on the same 40 questions would fit the
evaluation set rather than the problem, and the set is too small to hold out a validation
split.

## Consequences

- Answers use the measurably better ranking; the full-text column and GIN index cost little
  and remain ready.
- Revisit hybrid search when one of its preconditions appears: a larger corpus, content
  with identifiers users type verbatim (part numbers, VINs, model codes), a Polish stemmer
  (e.g. a Hunspell dictionary), or an evaluation set large enough for a validation split.
- The negative result is recorded so the idea is not re-implemented without new evidence.
