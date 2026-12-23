# 0014. A buy turn refines the current search

Status: Accepted · 2026-12-23

## Context

The conversation eval (`eval.conversations`) found that a search built over several turns
lost its earlier criteria. "Looking for a diesel estate car", then "Under 60k PLN", then
"2017 or newer, automatic" ended with only the last two criteria.

The buy step returned the filters extracted from the current message, with every other field
null, and the UI replaced the search with them. Whether earlier criteria survived depended on
whether the model happened to restate them from the history. The single-turn eval accepted
both behaviours, so it never caught this.

The sell flow does not have the problem. The form sends the current draft with each message,
and code merges the new facts into it ([ADR 0010](0010-server-side-copilot-conversations.md)).

## Options

1. **Ask the model to restate every criterion from the history.** This is a prompt change
   whose result varies between runs, and it is the behaviour that just failed.
2. **Merge in the UI, ignoring nulls.** It is deterministic, but the rule lives in the client:
   the eval, which runs the server's turn, could not measure it, and every other client would
   need the same logic.
3. **Merge on the server, like the draft.** The client sends the search it has. The buy step
   keeps it and replaces only the criteria stated now.

## Decision

Option 3.

- `CopilotTurnRequest.search` is a `ListingFilters`, the same model as the listings search.
  The UI sends its current filters, with empty form fields sent as null.
- The buy step returns `{**current, **stated}`, so the response is the whole search. A
  criterion the user restates ("from 2019" after "from 2017") replaces the old value.
- The eval sends the returned filters back with the next message, as the UI does.

## Consequences

- Refining a search works whatever the model restates. A graph test, an API test, an
  end-to-end test and the conversation eval cover it.
- The copilot also refines filters set by hand in the search form, and it keeps them.
- A criterion cannot be removed by asking ("any fuel is fine"), because a criterion that was
  not stated is kept. The search form clears it. Removal by request would need an explicit
  "clear" in the extraction contract. It is left out until users ask for it.
- `ListingFilters` is now both input and output of the copilot endpoint, so OpenAPI lists
  `ListingFilters-Input` and `ListingFilters-Output`.
