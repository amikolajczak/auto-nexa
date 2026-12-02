# 0008. Listing integrity: NULL for absent values, CHECK constraints in the database

Status: Accepted · 2026-12-02

## Context

The `listings` table had a server default on almost every column ('', 0, 'hatchback',
'2000-01-01', 'Polska', 'manual', ...), left over from a migration that backfilled new
columns. The ORM repeated them. Any write that omitted a field therefore recorded a made-up
fact, and the API forced placeholders even where a value cannot exist: a displacement for
electric cars, a first-registration date for new cars.

Allowed values were declared in three places (schema `Literal`s, catalog lists, string
literals such as `"active"`), two fields (`status`, `body_type`) accepted any text, PATCH had
no constraints at all, and nothing in the database prevented invalid rows written by
scripts, seeds or manual SQL.

## Options

**Absent values**

1. Keep defaults and placeholders. Simple, but queries cannot tell "electric" from
   "displacement unknown", and filters on placeholder values silently include wrong rows.
2. **NULL with explicit meaning**: nullable only where the domain allows absence, with
   cross-field rules stating when NULL is required or forbidden.

**Closed value sets in PostgreSQL**

1. Validate in the application only. Every other writer bypasses it.
2. Native `ENUM` types. Compact, but adding a value needs `ALTER TYPE`, removing or renaming
   one needs a type rebuild, and ORM migrations around them are awkward.
3. Lookup tables with foreign keys. Flexible and good for data editable by administrators,
   but needless joins and seed data for value sets that change only with code.
4. **Text columns with `CHECK (col IN (...))`**. Plain strings for the ORM and API; a change
   is a drop-and-recreate of one constraint in a migration.

## Decision

- NULL means "does not apply", never "unknown but defaulted". Nullable: `generation` (not
  every model has catalogued generations), `engine_capacity_cc` (electric), `plate_number`
  and the first-registration fields (new or unregistered vehicles). Invented defaults are
  dropped; kept defaults are true for every new row (`status = 'active'`, `equipment = []`,
  `created_at = now()`).
- Domain value sets are `StrEnum`s in `app/domain/enums.py`, the single source for schemas
  and catalog options.
- The database enforces value sets, ranges and the cross-field rules with named `CHECK`
  constraints (migration 013), for example
  `(fuel = 'electric') = (engine_capacity_cc IS NULL)`.
- The API enforces the same rules in `ListingCreate`, and PATCH is validated on the merged
  listing, so field-valid but inconsistent updates are rejected with 422.

## Consequences

- Invalid rows are rejected whoever writes them, and data means what it says.
- Rules exist twice: in Pydantic, for user-friendly 422 errors, and in SQL, as the last line
  of defence. A test reads the `CHECK` definitions from the database and fails when they
  drift from the enums, so a new enum value cannot ship without its migration.
- Migrations hard-code value lists instead of importing the enums, which keeps them
  reproducible as history.
- Removing the defaults exposed code that relied on them (a test factory without contact
  details); such code now fails loudly instead of writing empty strings.
- Upgrading a database whose rows violate a rule fails. That is intended: fixing such rows
  needs a human decision, not an invented value.
