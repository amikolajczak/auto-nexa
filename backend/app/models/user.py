from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy import false as sa_false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    last_name: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    phone: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Grants access to operational endpoints (/api/admin/*). Set via `python -m scripts.grant_admin`.
    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=sa_false())
    # One-time tokens are stored as SHA-256 hex digests; the plaintext only exists in the emailed link.
    email_verify_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    email_verify_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    password_reset_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    password_reset_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    listings = relationship("Listing", back_populates="owner", cascade="all, delete-orphan")
