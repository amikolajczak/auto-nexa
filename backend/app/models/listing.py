from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.domain.enums import ListingStatus


class Listing(Base):
    __tablename__ = "listings"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    make: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    model: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    generation: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    year: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    mileage: Mapped[int] = mapped_column(Integer, nullable=False)
    fuel: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    engine_capacity_cc: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    engine_power_hp: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    transmission: Mapped[str] = mapped_column(String(40), nullable=False, default="manual")
    drivetrain: Mapped[str] = mapped_column(String(40), nullable=False, default="fwd")
    body_type: Mapped[str] = mapped_column(String(40), nullable=False, default="hatchback")
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), index=True, nullable=False)
    vin: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    plate_number: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    first_registration_date: Mapped[date] = mapped_column(Date, nullable=False, default=date(2000, 1, 1))
    first_registration_country: Mapped[str] = mapped_column(String(80), nullable=False, default="Polska")
    current_registration_country: Mapped[str] = mapped_column(String(80), nullable=False, default="Polska")
    vehicle_condition: Mapped[str] = mapped_column(String(20), nullable=False, default="used")
    damage_status: Mapped[str] = mapped_column(String(20), nullable=False, default="undamaged")
    steering: Mapped[str] = mapped_column(String(10), nullable=False, default="lhd")
    seller_type: Mapped[str] = mapped_column(String(20), nullable=False, default="private")
    offer_type: Mapped[str] = mapped_column(String(20), nullable=False, default="sale")
    # Snapshotted from user profile on create (first name + phone only)
    contact_first_name: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    contact_phone: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    city: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    voivodeship: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    color: Mapped[str | None] = mapped_column(String(60), nullable=True)
    seats: Mapped[int | None] = mapped_column(Integer, nullable=True)
    doors: Mapped[int | None] = mapped_column(Integer, nullable=True)
    equipment: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default=ListingStatus.ACTIVE, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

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
