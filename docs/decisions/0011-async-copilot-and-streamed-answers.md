# 0011. Async copilot path, streamed answers over SSE

Status: Accepted · 2026-12-23

## Context

A copilot turn spends almost all of its time waiting on the model: two calls, each a few
hundred milliseconds to a few seconds. The endpoint was a plain `def`, so FastAPI ran it on
its thread pool (40 threads by default), and each turn held a thread for the whole wait.
About 40 concurrent turns per replica would therefore exhaust the pool, and listing requests
would queue behind them. The UI also showed nothing until the complete answer existed, which
for knowledge-base answers is the slowest part.

## Options

1. **Keep sync, raise the thread-pool size.** No code change, but threads are the wrong unit
   for waiting on the network, and nothing becomes visible sooner.
2. **Sync graph in a thread, stream through a queue.** Gives streaming, but each turn still
   holds a thread for its duration.
3. **Async model path**: `AsyncAnthropic`, async `CopilotModel`, async graph nodes, `ainvoke`;
   blocking work (SQLAlchemy, Redis, embeddings) moved to worker threads only for its own short
   duration. Streaming then costs little: the answer step forwards text as it arrives.
4. **Everything async**, including an async SQLAlchemy driver for all CRUD.

On the transport for streaming:

- **WebSocket**: two-way, but the copilot is request/response, and it needs its own auth
  and reconnect handling.
- **Server-Sent Events over a POST**: one-way, plain HTTP, the same bearer token and CORS
  rules as every other endpoint. The browser reads it with `fetch` and a stream reader.
  `EventSource` only supports GET without headers, so it is not used.

## Decision

Option 3 with SSE.

- `CopilotModel` methods are coroutines. `answer` takes an optional `on_text` sink and still
  returns the full text. The Anthropic implementation streams with `messages.stream` when a
  sink is given. SDK errors are mapped to the contract's errors the same way whether they
  happen before or during the stream.
- Graph nodes that call the model are async. Retrieval (embedding the question, the vector
  query) runs in `asyncio.to_thread`, so the event loop is never blocked by CPU or driver work.
- `POST /api/copilot/turn/stream` sends `delta` events with answer text, then one `done`
  event with the full response. `done.assistant_message` replaces the streamed text, because
  citation validation runs on the complete answer and may remove an invented `[n]`. Failures
  after the stream has started arrive as an `error` event (`status`, `detail`, `retry_after`).
  Authentication and the rate limit are checked first, so they remain ordinary 401/429.
  Replies written by code (sell/buy follow-ups) arrive as a single `done`.
- `POST /api/copilot/turn` stays, returning JSON from the same code path, for scripts and
  clients that do not stream.
- A turn opens its own database session instead of using `Depends(get_db)`: FastAPI 0.115
  closes yield-dependencies before a streaming body runs, and the graph needs the session
  while it streams. If the client disconnects, the turn's task is cancelled and nothing is
  stored.
- CRUD endpoints stay synchronous (option 4 rejected): they wait on the database, which is
  the real limit there, and an async driver would rewrite every query for no gain.

## Consequences

- An in-flight turn holds no thread while it waits on the model, so concurrency per replica
  is bounded by the model provider's limits and memory, not by the thread pool.
- Knowledge-base answers start appearing after the first tokens instead of after the whole
  answer.
- Two implementations of the contract (Anthropic, offline) and every test double had to
  become async. Tests drive coroutines with `asyncio.run`.
- Text already shown can still be replaced when the final event arrives (invented citation
  removed, or a refusal detected at the end). The UI swaps in the final text when `done`
  arrives.
