# 0002. Run database tests against real PostgreSQL

Status: Accepted · 2026-12-01

## Context

Most behaviour worth testing lives in the database layer: listing filters (`ILIKE`,
JSONB containment for equipment), pgvector cosine distance for retrieval, server-side
defaults, cascades and Alembic migrations. Until now the test suite covered only pure
helper functions, so none of this was verified, including who may edit or delete a listing.

## Options

1. **Mock the session / repositories.** Fast, but asserts on calls rather than results,
   and cannot catch a wrong SQL filter or a broken migration.
2. **SQLite in memory.** Fast and dependency-free, but it has no pgvector, no JSONB
   operators and different `ILIKE`/date semantics, so the riskiest queries could not run
   at all, and passing tests would not imply working production queries.
3. **Real PostgreSQL + pgvector**, the same image as `docker-compose.yml`, with the schema
   built by Alembic and each test wrapped in a rolled-back transaction.
4. **Testcontainers** (option 3, with the container started by the test session). Self-contained,
   but requires Docker wherever tests run and adds startup time to every local run.

## Decision

Option 3. Tests read `TEST_DATABASE_URL`. The session fixture runs `alembic upgrade head`,
so every CI run also verifies that migrations apply cleanly to an empty database. Each test
gets a session bound to an outer transaction with `join_transaction_mode="create_savepoint"`:
application code keeps calling `commit()`, which only releases a savepoint, and the outer
transaction is rolled back after the test.

In CI the database is a GitHub Actions service container. Locally it is the compose `db`
service. When `TEST_DATABASE_URL` is unset, database tests are skipped instead of failing,
so unit tests stay runnable without any infrastructure.

## Consequences

- Filters, authorization rules and migrations are tested against the engine that runs them
  in production.
- Rollback isolation keeps tests independent with no truncation or per-test schema rebuild.
- Code that opens its own connection outside the request session (for example the startup
  hook or `/health` using the global engine) is not covered by the rollback and must be
  tested separately or kept out of these tests.
- Local runs of the full suite need a running Postgres. Skipping instead of failing is
  convenient, but it means CI is the source of truth for database tests.
- Testcontainers remains an option if contributors without compose become common.
