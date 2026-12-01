# 0001. Record architecture decisions

Status: Accepted · 2026-12-01

## Context

The codebase makes several non-obvious choices (LangGraph routing, pgvector for retrieval,
local vs. S3 storage, an offline mode without API keys). The reasons behind them lived only
in the author's head. A reader could see *what* the code does but not *why*, which options
were rejected, or which trade-offs were accepted knowingly.

## Options

1. **Comments in code.** Close to the implementation, but scattered, and they describe
   the code rather than the alternatives that were not chosen.
2. **A single design document.** Easy to start, but it drifts from reality and hides
   when and why a decision changed.
3. **Architecture Decision Records** (Michael Nygard's format): one short, numbered,
   immutable file per decision.

## Decision

Use ADRs in `docs/decisions/`, numbered `NNNN-kebab-case-title.md`, with the sections
*Context*, *Options*, *Decision*, *Consequences*.

- An ADR is written in the same pull request as the change it justifies.
- Accepted ADRs are not rewritten. A changed decision gets a new ADR that
  *supersedes* the old one, and the old one's status is updated to point to it.
- Decisions not to do something (for example, deferring a migration) are recorded too.

## Consequences

- Reviewers and future contributors can read the reasoning in minutes, without
  reverse-engineering it from the code.
- Writing the options down forces alternatives to be considered before implementing.
- Small ongoing cost: one extra file per significant change. Trivial changes do not
  need an ADR.
