from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

Fuel = Literal["petrol", "diesel", "hybrid", "electric", "lpg", "cng"]
Transmission = Literal["manual", "automatic"]
Drivetrain = Literal["fwd", "rwd", "awd"]
VehicleCondition = Literal["new", "used"]
DamageStatus = Literal["undamaged", "damaged"]
Steering = Literal["lhd", "rhd"]
SellerType = Literal["private", "company"]
OfferType = Literal["sale", "leasing"]


class ListingImageOut(BaseModel):
    id: int
    url: str
    content_type: str
    sort_order: int
    is_primary: bool

    model_config = {"from_attributes": True}


class ListingCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    make: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=80)
    generation: str = Field(min_length=1, max_length=120)
    year: int = Field(ge=1950, le=2100)
    mileage: int = Field(ge=0)
    fuel: Fuel
    engine_capacity_cc: int = Field(ge=0, le=20000)
    engine_power_hp: int = Field(ge=1, le=2000)
    transmission: Transmission
    drivetrain: Drivetrain
    body_type: str = Field(min_length=1, max_length=40)
    price: Decimal = Field(gt=0)
    vin: str = Field(min_length=5, max_length=32)
    plate_number: str = Field(min_length=2, max_length=32)
    first_registration_date: date
    first_registration_country: str = Field(min_length=2, max_length=80)
    current_registration_country: str = Field(min_length=2, max_length=80)
    vehicle_condition: VehicleCondition
    damage_status: DamageStatus
    steering: Steering
    seller_type: SellerType
    offer_type: OfferType
    city: str = Field(min_length=1, max_length=120)
    voivodeship: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1)
    color: str | None = Field(default=None, max_length=60)
    seats: int | None = Field(default=None, ge=1, le=20)
    doors: int | None = Field(default=None, ge=1, le=10)
    equipment: list[str] = Field(default_factory=list)
    # contact_first_name / contact_phone are set server-side from the user profile


class ListingUpdate(BaseModel):
    title: str | None = None
    make: str | None = None
    model: str | None = None
    generation: str | None = None
    year: int | None = None
    mileage: int | None = None
    fuel: Fuel | None = None
    engine_capacity_cc: int | None = None
    engine_power_hp: int | None = None
    transmission: Transmission | None = None
    drivetrain: Drivetrain | None = None
    body_type: str | None = None
    price: Decimal | None = None
    vin: str | None = None
    plate_number: str | None = None
    first_registration_date: date | None = None
    first_registration_country: str | None = None
    current_registration_country: str | None = None
    vehicle_condition: VehicleCondition | None = None
    damage_status: DamageStatus | None = None
    steering: Steering | None = None
    seller_type: SellerType | None = None
    offer_type: OfferType | None = None
    city: str | None = None
    voivodeship: str | None = None
    description: str | None = None
    color: str | None = None
    seats: int | None = None
    doors: int | None = None
    equipment: list[str] | None = None
    status: str | None = None


class ListingOut(BaseModel):
    id: int
    owner_id: int
    title: str
    make: str
    model: str
    generation: str
    year: int
    mileage: int
    fuel: str
    engine_capacity_cc: int
    engine_power_hp: int
    transmission: str
    drivetrain: str
    body_type: str
    price: Decimal
    vin: str
    plate_number: str
    first_registration_date: date
    first_registration_country: str
    current_registration_country: str
    vehicle_condition: str
    damage_status: str
    steering: str
    seller_type: str
    offer_type: str
    contact_first_name: str
    contact_phone: str
    city: str
    voivodeship: str
    color: str | None
    seats: int | None
    doors: int | None
    equipment: list[str]
    description: str
    status: str
    created_at: datetime
    images: list[ListingImageOut] = []

    model_config = {"from_attributes": True}


class ListingListResponse(BaseModel):
    items: list[ListingOut]
    total: int
    page: int
    page_size: int


class PresignRequest(BaseModel):
    content_type: str
    filename: str = "photo.jpg"


class PresignResponse(BaseModel):
    upload_url: str
    object_key: str
    public_url: str


class ConfirmImageRequest(BaseModel):
    object_key: str
    content_type: str
    is_primary: bool = False
