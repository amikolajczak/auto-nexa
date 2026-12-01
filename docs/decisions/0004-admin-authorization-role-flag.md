# 0004. Authorize operational endpoints with a user role flag

Status: Accepted · 2026-12-02

## Context

`/api/admin/reindex` deletes and rebuilds the knowledge base and, with an embedding key
configured, spends money on every call. `/api/admin/documents` lists internal documents.
Neither endpoint had any authorization, so any anonymous client could trigger a reindex.

The project has a single kind of privileged operation and a single operator. Users already
authenticate with JWTs issued by the API.

## Options

1. **Static API key** in a header, compared with a secret from configuration. Simple and
   good for machine-to-machine calls, but it is a second credential system, has no notion
   of *who* acted, and rotating it means redeploying.
2. **Boolean `is_admin` on the user**, checked by a `require_admin` dependency. Reuses the
   existing JWT authentication, so audit logs can name the user.
3. **Roles and permissions tables (RBAC).** Flexible, but it adds schema, seed data and UI
   for a single role that exists today.
4. **Do not expose the operations over HTTP**, run them only as CLI commands. Safe, but the
   reindex is useful to trigger after editing knowledge files in a running environment.

## Decision

Option 2. The `/admin` router declares `Depends(require_admin)` once, so new admin routes
are protected by default rather than by remembering to add a check per route. Unauthenticated
requests get 401, authenticated non-admins get 403.

Admin rights are granted with `python -m scripts.grant_admin <email>`, deliberately not via
the API: shell access to the API container is the bootstrap trust boundary.

## Consequences

- No new credentials or configuration; tokens and expiry work as for every user.
- The JWT does not carry the flag, so revoking admin rights takes effect on the next request
  (the user is loaded from the database on each call).
- If a second privileged role appears (for example a moderator), the flag should be replaced
  with a role column or option 3, through a new ADR that supersedes this one.
