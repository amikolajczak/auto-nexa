# 0013. Emails in the language of the request that sends them

Status: Accepted · 2026-12-23

## Context

The verification and password-reset emails were Polish only, while the UI is Polish and
English ([ADR 0012](0012-coded-api-errors-translated-in-the-ui.md)). That ADR assumed that
localizing them needed the user's language stored on the account.

Every email the system sends is triggered by a request from the UI: registration, "resend
activation link" and "forgot password". None is sent later by a background job.

## Options

1. **A preferred-language column on the account**, set at registration and updated when the
   user changes it. This needs a migration and a way to keep the column current. It is still
   wrong when someone who registered in Polish asks for a reset from the English UI.
2. **`Accept-Language` header.** It is implicit, set by the browser rather than by the UI's
   language switch, and needs parsing and negotiation for a choice between two values.
3. **A `language` field in the requests that send email.** The UI sends the language it is
   showing, and the email is written in it.

## Decision

Option 3.

- `RegisterRequest`, `ResendVerificationRequest` and `ForgotPasswordRequest` have
  `language: "pl" | "en"`. It is the same `Language` type the knowledge base uses. It
  defaults to Polish, so older clients and scripts keep working. Any other value is a 422.
- `app/services/email.py` keeps one template per language for each email. The templates are
  written per language rather than translated by key, because the wording differs, for
  example the greeting for a user without a first name.
- The frontend adds the current UI language, the one kept on `<html lang>`, to these
  three requests.

## Consequences

- The email matches the screen the user has just used, including when they switch language
  between registering and resetting a password.
- No schema change. If the system ever sends emails that no request triggers (reminders,
  notifications), that is the point to store a preference on the account. The templates can
  stay as they are.
- A third language needs a template for each email and a value in `Language`. The type
  checker does not require a dictionary to have every key, so the tests send each email in
  both languages.
