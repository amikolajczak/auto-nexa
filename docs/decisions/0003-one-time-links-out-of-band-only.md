# 0003. Deliver one-time links only out-of-band

Status: Accepted · 2026-12-02

## Context

Email verification and password reset work by sending a link with a one-time token. To make
local development possible without a mailbox, the API also returned that link in the HTTP
response (`verify_url`, `action_url`) whenever `APP_ENV=development` **or** SMTP was not
configured.

Possession of the reset link is the only proof of identity in a reset. Returning it to
whoever called `POST /auth/forgot-password` meant anyone who knew an email address could
reset that account's password. Every deployment without SMTP was affected, including a demo
environment run from `.env.example`. As a side effect, the link was only present for
existing accounts, so the response also revealed whether an email was registered.

## Options

1. **Keep returning links, but only when `APP_ENV=development`.** Narrower, but it still
   relies on a single setting being right in every environment, and a public demo is
   exactly where the setting tends to be left at its default.
2. **Return links only in demo mode.** Demo deployments are the ones most likely to be
   public, so this keeps the vulnerability where it is most exposed.
3. **Never return one-time links over HTTP.** Deliver them only through the out-of-band
   channel: SMTP when configured, otherwise the API log on the developer's own machine.

## Decision

Option 3. `RegisterResponse` and `MessageResponse` no longer have link fields, and the
frontend no longer renders "dev links". Without SMTP, `send_email` writes the message as a
structured `email_console` log entry, which is how developers retrieve the link locally.

Responses to `forgot-password` and `resend-verification` are identical whether or not the
account exists.

## Consequences

- Possessing the link again requires access to the mailbox (or to the server's logs).
- Local testing of verification and reset takes one extra step: reading the API log.
- Tests read links the same way a user does, from a captured outbox, rather than from the
  response.
- Logging links is acceptable only where the log is private to the developer. Production
  must not run without SMTP when email verification is required; this is enforced
  separately at configuration load.
