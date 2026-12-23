from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, Field, field_validator, model_validator

from app.core.security import BCRYPT_MAX_PASSWORD_BYTES
from app.rag.languages import DEFAULT_LANGUAGE, Language
from app.schemas.rules import ValidationCode, rule, violations


def _fits_bcrypt(value: str) -> str:
    if len(value.encode("utf-8")) > BCRYPT_MAX_PASSWORD_BYTES:
        raise rule(
            ValidationCode.PASSWORD_TOO_LONG,
            "Password can be at most {max_bytes} bytes",
            max_bytes=BCRYPT_MAX_PASSWORD_BYTES,
        )
    return value


class MessageCode(StrEnum):
    """Codes of successful responses that carry a message for the user."""

    REGISTERED = "registered"
    REGISTERED_VERIFY_EMAIL = "registered_verify_email"
    EMAIL_VERIFIED = "email_verified"
    VERIFICATION_SENT = "verification_sent"
    RESET_LINK_SENT = "reset_link_sent"
    PASSWORD_CHANGED = "password_changed"


# Length in characters is checked by Field; bcrypt's limit is in UTF-8 bytes.
NewPassword = Annotated[str, Field(min_length=8, max_length=128), AfterValidator(_fits_bcrypt)]


class RegisterRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=32)
    password: NewPassword
    password_confirm: str = Field(min_length=8, max_length=128)
    language: Language = Field(DEFAULT_LANGUAGE, description="UI language; the email is sent in it (ADR 0013).")

    @field_validator("phone")
    @classmethod
    def phone_digits(cls, v: str) -> str:
        cleaned = v.strip()
        digits = sum(c.isdigit() for c in cleaned)
        if digits < 7:
            raise rule(ValidationCode.PHONE_INVALID, "Phone number is not valid")
        return cleaned

    @model_validator(mode="after")
    def passwords_match(self) -> "RegisterRequest":
        if self.password != self.password_confirm:
            violations(
                "RegisterRequest",
                [(ValidationCode.PASSWORDS_MISMATCH, "Passwords do not match", "password_confirm")],
                self.password_confirm,
            )
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterResponse(BaseModel):
    message: str
    code: MessageCode
    email: EmailStr


class MessageResponse(BaseModel):
    """A message for the user: English `message`, translated by clients from `code` (ADR 0012)."""

    message: str
    code: MessageCode


class ForgotPasswordRequest(BaseModel):
    email: EmailStr
    language: Language = Field(DEFAULT_LANGUAGE, description="UI language; the email is sent in it (ADR 0013).")


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=128)
    password: NewPassword
    password_confirm: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self) -> "ResetPasswordRequest":
        if self.password != self.password_confirm:
            violations(
                "ResetPasswordRequest",
                [(ValidationCode.PASSWORDS_MISMATCH, "Passwords do not match", "password_confirm")],
                self.password_confirm,
            )
        return self


class ResendVerificationRequest(BaseModel):
    email: EmailStr
    language: Language = Field(DEFAULT_LANGUAGE, description="UI language; the email is sent in it (ADR 0013).")


class UserOut(BaseModel):
    id: int
    email: EmailStr
    first_name: str
    last_name: str
    phone: str
    email_verified: bool

    model_config = {"from_attributes": True}
