# 0010. Copilot conversations are kept on the server

Status: Accepted · 2026-12-23

## Context

The browser sent the whole conversation with every copilot turn, and the server passed it to
the model as context. The server trusted whatever the client sent: a client could put any
words in the assistant's mouth, the request grew with every turn, and nothing about a
conversation existed server-side for debugging. The UI already asked visitors to sign in
before using the copilot, but the endpoint accepted anonymous requests, each of which now
costs real model calls.

## Options

1. **Keep client-sent history**, validated and truncated. No storage, but the history is still
   whatever the client claims.
2. **LangGraph checkpointer** (`PostgresSaver`) keyed by thread id. Stores the full graph state
   after each step, in tables and a format owned by the library; the installed LangGraph 0.2
   would need a major upgrade, and checkpoints of internal state (retrieved passages, drafts)
   are more than a conversation needs.
3. **Own tables**: `copilot_threads` and `copilot_messages`, written by the API after each
   completed turn.

## Decision

Option 3, for signed-in users only (the endpoint now requires authentication, matching the UI).

- A turn names a `thread_id` (from the previous response) or none to start a thread. The server
  loads the last 8 messages as history and, only if the turn completes, stores the user message
  and the reply. Failed turns (model unavailable, unusable output) leave the thread unchanged.
- A thread belongs to the user who started it. An id that is unknown or belongs to someone else
  starts a new thread rather than failing: a stale id in a browser (another account signed in,
  a purged thread) never leaks a conversation or blocks the copilot.
- The listing draft is still sent by the client: the user edits it in the form between turns,
  so the client's copy is the current one.
- Retention: `scripts/purge_copilot_threads.py --days 30` deletes idle threads and their
  messages; a user's threads also go with the account (`ON DELETE CASCADE`).

## Consequences

- The model sees only turns the server stored; a client cannot forge earlier replies. Requests
  stay small however long the conversation is.
- Two inserts per turn and one indexed range read (`thread_id, id`): ordinary OLTP load.
- Conversations are personal data held by the service, so the purge has to run on a schedule
  in any real deployment.
- Graph state is not checkpointed: a turn interrupted mid-graph is simply not stored, which
  is fine for single-request turns but would need revisiting for long-running, resumable runs.
