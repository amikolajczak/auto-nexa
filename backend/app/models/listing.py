from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.domain.enums import ListingStatus


class Listing(Base):
    __tablename__ = "listings"
    __table_args__ = (
        # Mirrors migration 014: the public feed (active, newest first). CHECK constraints live
        # in migration 013 only and are verified against the enums by tests.
        Index(
            "ix_listings_active_feed",
            text("created_at DESC"),
            text("id DESC"),
            postgresql_where=text("status = 'active'"),
        ),
        # Migration 015: exact catalog matches and substring search on free text.
        Index("ix_listings_make_model", func.lower(text("make")), func.lower(text("model"))),
        Index("ix_listings_title_trgm", "title", postgresql_using="gin", postgresql_ops={"title": "gin_trgm_ops"}),
        Index("ix_listings_city_trgm", "city", postgresql_using="gin", postgresql_ops={"city": "gin_trgm_ops"}),
        # Migration 016: a vehicle can have only one active listing.
        Index(
            "uq_listings_active_vin",
            func.upper(text("vin")),
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    make: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    # NULL = absent, never a placeholder (migration 012, ADR 0008):
    # not every model has catalogued generations
    generation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    year: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    mileage: Mapped[int] = mapped_column(Integer, nullable=False)
    fuel: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    # electric cars have no displacement
    engine_capacity_cc: Mapped[int | None] = mapped_column(Integer, nullable=True)
    engine_power_hp: Mapped[int] = mapped_column(Integer, nullable=False)
    transmission: Mapped[str] = mapped_column(String(40), nullable=False)
    drivetrain: Mapped[str] = mapped_column(String(40), nullable=False)
    body_type: Mapped[str] = mapped_column(String(40), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), index=True, nullable=False)
    vin: Mapped[str] = mapped_column(String(32), nullable=False)
    # new or not-yet-registered cars have no registration
    plate_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    first_registration_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    first_registration_country: Mapped[str | None] = mapped_column(String(80), nullable=True)
    current_registration_country: Mapped[str | None] = mapped_column(String(80), nullable=True)
    vehicle_condition: Mapped[str] = mapped_column(String(20), nullable=False)
    damage_status: Mapped[str] = mapped_column(String(20), nullable=False)
    steering: Mapped[str] = mapped_column(String(10), nullable=False)
    seller_type: Mapped[str] = mapped_column(String(20), nullable=False)
    offer_type: Mapped[str] = mapped_column(String(20), nullable=False)
    # Snapshotted from user profile on create (first name + phone only)
    contact_first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    contact_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    voivodeship: Mapped[str] = mapped_column(String(80), nullable=False)
    color: Mapped[str | None] = mapped_column(String(60), nullable=True)
    seats: Mapped[int | None] = mapped_column(Integer, nullable=True)
    doors: Mapped[int | None] = mapped_column(Integer, nullable=True)
    equipment: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=ListingStatus.ACTIVE, server_default=ListingStatus.ACTIVE.value, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    # Python-side on update: now() would be the transaction start, identical to created_at when
    # a listing is created and edited in one transaction.
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=lambda: datetime.now(UTC)
    )

    owner = relationship("User", back_populates="listings")
    images = relationship(
        "ListingImage",
        back_populates="listing",
        cascade="all, delete-orphan",
        order_by="ListingImage.sort_order",
    )


class ListingImage(Base):
    __tablename__ = "listing_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)

    listing = relationship("Listing", back_populates="images")
