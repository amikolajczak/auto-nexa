# 0012. Coded API errors, translated in the UI

Status: Accepted · 2026-12-23

## Context

The UI is in Polish and English. The API's own texts were not. Error details were English,
the auth success messages and some validation messages were Polish, and the frontend showed
whatever arrived. A Polish user saw "Invalid credentials", and an English user saw "Hasła nie
są zgodne". The login page also decided whether to offer "resend verification link" by
searching the error text for "not verified". Any rewording of that message would silently
break the feature.

## Options

1. **Translate on the server.** Read `Accept-Language` and return localized `detail`. Every
   endpoint and validator then needs the request's language, pydantic's messages need a
   translation layer, and the copy lives in the backend although the UI owns the tone and
   wording.
2. **Translate the English text on the client**, keyed by the message itself. No backend change,
   but every rewording breaks a translation and nothing checks the mapping.
3. **Stable codes, translated on the client.** The API keeps a technical English `detail` and
   adds a machine-readable `code`. The UI maps codes to its own dictionaries and falls back to
   `detail` for codes it does not know.

## Decision

Option 3.

- Errors raised by endpoints are `ApiError(status, ErrorCode.X, "English detail")`.
  `ErrorCode` (`app/api/errors.py`) is a `StrEnum`, and a handler renders it as
  `{"detail": "...", "code": "..."}`. The HTTP status still carries the class of error. The
  code only says which one it is.
- Validation errors keep FastAPI's 422 shape. Each issue's `type` is its code: pydantic's own
  types (`missing`, `string_too_short`, ...) or the backend's rules from `ValidationCode`
  (`app/schemas/rules.py`), raised as `PydanticCustomError` with the limit in `ctx` (for
  example `max_bytes`). Rules that span fields report each problem at the field it concerns.
  All problems are reported at once, so the form can show every one, not only the first.
- Success messages the UI shows (`RegisterResponse`, `MessageResponse`) carry a `MessageCode`
  next to `message`.
- The copilot's SSE `error` event (ADR 0011) carries the same `code`.
- The frontend translates `error.<code>`, `validation.<type>` (interpolating `ctx`) and
  `message.<code>`. It names the field with the form's own label and uses the UI language from
  `<html lang>`. A code without a translation falls back to the English text, never to the raw
  body. Logic branches on codes, not on text (`email_not_verified` on the login page).
- A backend test parses `frontend/src/i18n/{pl,en}.ts` and fails if any `ErrorCode`,
  `ValidationCode` or `MessageCode` has no translation. Adding a code without its copy fails
  in CI, not in front of a user.

## Consequences

- Wording changes are frontend-only, and backend texts can be reworded without breaking the UI.
- Codes are part of the API contract. Renaming one is a breaking change, so codes are added,
  not renamed.
- `detail` stays English and is what logs, scripts and API clients without the UI read.
- Pydantic types without a translation still show pydantic's English message.
  `value_error` is one of them: it is generic, so its own message is the better fallback.
- Emails (verification, password reset) are still Polish only. They are sent outside a
  request the UI controls, so localizing them needs the user's language stored on the
  account. That is a separate change.
  *Update:* [ADR 0013](0013-emails-in-the-language-of-the-request.md) localizes them without a
  stored preference. Every email is triggered by a UI request, and that request carries the language.
