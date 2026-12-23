# 0009. A narrow, typed contract with the language model

Status: Accepted · 2026-12-23

## Context

The copilot made one call per message: a single prompt asked the model to classify the intent,
extract listing fields or search filters, and write the reply, all as JSON written into plain
text. The response was then recovered with regular expressions (strip code fences, find the
first `{...}`, fall back to a regex for `"assistant_message": "..."`), and the API endpoint had
a last-resort check that hid replies starting with `{"intent"`. Malformed output surfaced as
broken chat bubbles; API failures were turned into a fake `intent: other` reply; and the
prompt mixed instructions, the catalog, the client-supplied draft and the user's message in
one string.

## Options

1. **Keep one prompt, harden the parsing.** Cheapest change, but it keeps guessing at the
   format and gives the model the job of writing UI copy.
2. **Forced tool use** (`tool_choice` naming a tool whose input schema is the result). Gives
   schema-shaped output, but the current models reject forced tool choice, and tools are
   meant for actions, not for returning data.
3. **Structured outputs** (`output_config.format` with a JSON schema): generation is
   constrained to the schema and the SDK's `messages.parse(output_format=Model)` returns a
   validated Pydantic object.

On scope:

- **A model-written reply for every intent** keeps the model in the loop for text that code
  can produce exactly (which field is missing, which filters were set).
- **Model only where language understanding is needed**: classification, extraction and
  knowledge-base answers.

## Decision

Option 3, with the narrow scope. `app/llm/contracts.py` defines a `CopilotModel` with four
operations and their result types: `classify -> Intent`, `extract_listing -> ListingFacts`,
`extract_filters -> FilterExtraction`, `answer -> str`. Enum fields (fuel, body type, ...) use
the domain enums, so the schema itself rules out invented values. Follow-up questions and
confirmations are produced by the graph from these results.

- `AnthropicCopilotModel` calls `messages.parse` per operation and checks `stop_reason`
  before using a result: `refusal` raises `LLMRefused`, `max_tokens` or a missing parse
  raises `LLMOutputError`. Network errors, timeouts, rate limits, overload and spending
  limits raise `LLMUnavailable` with a retry hint; client errors (400/401/403/404) propagate,
  because they are bugs, not outages.
- Prompt layout: instructions and the catalog in `system` (marked cacheable), earlier turns
  as real conversation messages, the draft and the user's message wrapped in tags in the last
  user message.
- `OfflineCopilotModel` implements the same contract with the keyword heuristics, so the
  graph has a single code path with or without an API key.
- One model, `claude-haiku-5-5` by default, with thinking disabled and low effort for these
  short tasks (`COPILOT_MODEL` switches it; Opus does not accept disabled thinking, so only
  its effort is lowered). The choice is checked by `eval/copilot.py`.

## Consequences

- No JSON is parsed out of text anywhere; invalid output is an explicit error, not a broken
  message. The regex recovery code is deleted.
- Each message costs two small model calls (classify, then extract or answer) instead of one
  large one. The calls are short and cheap on Haiku; classification could be skipped for an
  obvious follow-up later if it matters.
- Every contract is testable without the network: tests drive the graph with a fake model and
  check the Anthropic implementation against a recording fake client.
- Replies other than knowledge-base answers are no longer phrased by the model; they are
  consistent and translated, but less conversational.
