# 0005. Localized knowledge base with language-routed retrieval

Status: Accepted · 2026-12-02

## Context

The UI is available in Polish and English, but the knowledge base (FAQ, listing guide,
terms, data policy) existed only in Polish. An English-speaking user asking
"How long do I have to edit a listing?" therefore got Polish excerpts and Polish source
titles back. Retrieval also had to bridge languages: an English question had to match
Polish text through embeddings alone, because full-text search cannot match words that
do not occur in the document.

The corpus is small (5 documents, about 500 words), and the UI language is sent with
every copilot request.

## Options

1. **Keep a Polish-only corpus and rely on a cross-lingual embedding model.** No content
   to maintain, but answers and citations stay in Polish for English users, full-text
   search is useless for English questions, and it forces the largest embedding models.
2. **Translate on the fly** (translate the question to Polish, or the answer to English,
   with an LLM). No duplicated content, but it adds latency, cost and a dependency on an
   API key to every question, and the offline mode loses English answers entirely.
3. **Maintain a translated corpus per language and retrieve from the matching one.**
   Answers, excerpts and citations are in the user's language and same-language retrieval
   is easier for both embeddings and full-text search. The cost is keeping translations in sync.

## Decision

Option 3.

- Documents live in `knowledge/<lang>/` with the same file names in every language
  (`pl/terms.md`, `en/terms.md`). Each `documents` row has a `language`, its path is
  language-qualified, and its title is taken from the document's own heading.
- Retrieval searches only the corpus of the requested language.
- The query language is detected (restricted to Polish and English). When detection is
  confident, the answer comes from that language's corpus; otherwise the UI language is
  used. A confidently detected unsupported language gets a message that the assistant
  supports Polish and English.
- The UI language is **not** switched automatically. Short messages such as
  "Audi A4 2015" carry no language signal, and a Polish user typing an English term
  would see the whole interface change. Instead, the UI offers a one-click switch.
- Translated legal documents (terms, data policy) state that the Polish version prevails.

## Consequences

- English users get English answers and sources, also in offline mode.
- Every content change must be made in both languages. A test fails CI when a document
  or section exists in one language but not the other. It checks structure, not
  meaning, so translations still need human review.
- The index holds each document once per language (2× rows); irrelevant at this size.
- Language detection uses py3langid (4.6 MB, numpy only) with a 0.9 confidence threshold.
  lingua is more accurate on very short texts, but its wheel is ~170 MB, which is out of
  proportion for telling two languages apart. Tests pin the behaviour on representative
  questions, language-neutral inputs ("Audi A4 2015") and other languages.
- Only knowledge-base answers follow the question's language. Sell and buy replies stay
  in the UI language, because they drive UI forms and filters labelled in that language.
- Cross-language questions remain possible (an English question with the Polish UI when
  detection is unsure), so the embedding model still needs to be multilingual; its
  choice is recorded separately.
