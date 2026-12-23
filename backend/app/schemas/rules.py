"""Coded validation rules: a broken rule is a 422 issue whose `type` is a ValidationCode (ADR 0012).

Pydantic's own checks already report stable types (`missing`, `string_too_short`, ...); rules
written in this code base raise through `violations` so clients can translate them the same way
and see which field each one is about.
"""

from enum import StrEnum
from typing import Any, NoReturn

from pydantic import ValidationError
from pydantic_core import InitErrorDetails, PydanticCustomError


class ValidationCode(StrEnum):
    PASSWORD_TOO_LONG = "password_too_long"
    PHONE_INVALID = "phone_invalid"
    PASSWORDS_MISMATCH = "passwords_mismatch"
    CAPACITY_NOT_FOR_ELECTRIC = "capacity_not_for_electric"
    CAPACITY_REQUIRED = "capacity_required"
    REGISTRATION_REQUIRED = "registration_required"
    REGISTRATION_IN_FUTURE = "registration_in_future"
    REGISTRATION_BEFORE_YEAR = "registration_before_year"


def rule(code: ValidationCode, message: str, **ctx: Any) -> PydanticCustomError:
    """One broken rule, for field validators (pydantic puts the field in `loc`)."""
    return PydanticCustomError(code.value, message, ctx or None)


Issue = tuple[ValidationCode, str, str | None]  # code, English message, field it concerns


def violations(model: str, issues: list[Issue], value: Any) -> NoReturn:
    """Raise every broken cross-field rule at once, each with the field it concerns."""
    raise ValidationError.from_exception_data(
        model,
        [
            InitErrorDetails(type=rule(code, message), loc=(field,) if field else (), input=value)
            for code, message, field in issues
        ],
    )
