from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any, Self

from pydantic import AfterValidator, BaseModel, Field, ValidationInfo, field_validator, model_validator

from app.catalog.constants import normalize_equipment
from app.domain.enums import (
    BodyType,
    DamageStatus,
    Drivetrain,
    Fuel,
    ListingStatus,
    OfferType,
    SellerType,
    Steering,
    Transmission,
    VehicleCondition,
)
from app.schemas.rules import Issue, ValidationCode, violations


class ListingImageOut(BaseModel):
    id: int
    url: str
    content_type: str
    sort_order: int
    is_primary: bool

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def _public_url(cls, data: Any, info: ValidationInfo) -> Any:
        """Images are stored by object key; the URL depends on the storage backend (context)."""
        if isinstance(data, dict) or not info.context:
            return data
        return {
            "id": data.id,
            "url": info.context["storage"].public_url(data.object_key),
            "content_type": data.content_type,
            "sort_order": data.sort_order,
            "is_primary": data.is_primary,
        }


def _normalize_vin(value: str) -> str:
    return value.strip().upper()


# Field constraints are declared once and shared by create and update payloads.
Title = Annotated[str, Field(min_length=3, max_length=200)]
Make = Annotated[str, Field(min_length=1, max_length=80)]
ModelName = Annotated[str, Field(min_length=1, max_length=80)]
Generation = Annotated[str, Field(min_length=1, max_length=120)]
Year = Annotated[int, Field(ge=1950, le=2100)]
Mileage = Annotated[int, Field(ge=0)]
EngineCapacity = Annotated[int, Field(ge=50, le=20000)]
EnginePower = Annotated[int, Field(ge=1, le=2000)]
Price = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
Vin = Annotated[str, Field(min_length=5, max_length=32), AfterValidator(_normalize_vin)]
PlateNumber = Annotated[str, Field(min_length=2, max_length=32)]
Country = Annotated[str, Field(min_length=2, max_length=80)]
City = Annotated[str, Field(min_length=1, max_length=120)]
Voivodeship = Annotated[str, Field(min_length=1, max_length=80)]
Description = Annotated[str, Field(min_length=1)]
Color = Annotated[str, Field(max_length=60)]
Seats = Annotated[int, Field(ge=1, le=20)]
Doors = Annotated[int, Field(ge=1, le=10)]


class ListingCreate(BaseModel):
    """A complete, consistent listing. Also validates the merged state of every PATCH."""

    title: Title
    make: Make
    model: ModelName
    generation: Generation | None = None
    year: Year
    mileage: Mileage
    fuel: Fuel
    engine_capacity_cc: EngineCapacity | None = None
    engine_power_hp: EnginePower
    transmission: Transmission
    drivetrain: Drivetrain
    body_type: BodyType
    price: Price
    vin: Vin
    plate_number: PlateNumber | None = None
    first_registration_date: date | None = None
    first_registration_country: Country | None = None
    current_registration_country: Country | None = None
    vehicle_condition: VehicleCondition
    damage_status: DamageStatus
    steering: Steering
    seller_type: SellerType
    offer_type: OfferType
    city: City
    voivodeship: Voivodeship
    description: Description
    color: Color | None = None
    seats: Seats | None = None
    doors: Doors | None = None
    equipment: list[str] = Field(default_factory=list)
    # contact_first_name / contact_phone are set server-side from the user profile

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        """Rules that span fields. NULL means "does not apply", never "unknown but defaulted"."""
        problems: list[Issue] = []
        if self.fuel == Fuel.ELECTRIC and self.engine_capacity_cc is not None:
            problems.append(
                (
                    ValidationCode.CAPACITY_NOT_FOR_ELECTRIC,
                    "Electric vehicles have no engine capacity",
                    "engine_capacity_cc",
                )
            )
        if self.fuel != Fuel.ELECTRIC and self.engine_capacity_cc is None:
            problems.append(
                (
                    ValidationCode.CAPACITY_REQUIRED,
                    "Engine capacity is required unless the vehicle is electric",
                    "engine_capacity_cc",
                )
            )
        registration = {
            "first_registration_date": self.first_registration_date,
            "first_registration_country": self.first_registration_country,
            "current_registration_country": self.current_registration_country,
        }
        if self.vehicle_condition == VehicleCondition.USED:
            for name, value in registration.items():
                if value is None:
                    problems.append((ValidationCode.REGISTRATION_REQUIRED, "Required for a used vehicle", name))
        if self.first_registration_date is not None:
            if self.first_registration_date > datetime.now(UTC).date():
                problems.append(
                    (
                        ValidationCode.REGISTRATION_IN_FUTURE,
                        "First registration cannot be in the future",
                        "first_registration_date",
                    )
                )
            if self.first_registration_date.year < self.year:
                problems.append(
                    (
                        ValidationCode.REGISTRATION_BEFORE_YEAR,
                        "First registration cannot precede the production year",
                        "first_registration_date",
                    )
                )
        if problems:
            violations(type(self).__name__, problems, None)
        return self


class ListingUpdate(BaseModel):
    """Partial update: only fields present are applied, then the result is re-validated as a whole."""

    title: Title | None = None
    make: Make | None = None
    model: ModelName | None = None
    generation: Generation | None = None
    year: Year | None = None
    mileage: Mileage | None = None
    fuel: Fuel | None = None
    engine_capacity_cc: EngineCapacity | None = None
    engine_power_hp: EnginePower | None = None
    transmission: Transmission | None = None
    drivetrain: Drivetrain | None = None
    body_type: BodyType | None = None
    price: Price | None = None
    vin: Vin | None = None
    plate_number: PlateNumber | None = None
    first_registration_date: date | None = None
    first_registration_country: Country | None = None
    current_registration_country: Country | None = None
    vehicle_condition: VehicleCondition | None = None
    damage_status: DamageStatus | None = None
    steering: Steering | None = None
    seller_type: SellerType | None = None
    offer_type: OfferType | None = None
    city: City | None = None
    voivodeship: Voivodeship | None = None
    description: Description | None = None
    color: Color | None = None
    seats: Seats | None = None
    doors: Doors | None = None
    equipment: list[str] | None = None
    status: ListingStatus | None = None


class ListingOut(BaseModel):
    id: int
    owner_id: int
    title: str
    make: str
    model: str
    generation: str | None
    year: int
    mileage: int
    fuel: Fuel
    engine_capacity_cc: int | None
    engine_power_hp: int
    transmission: Transmission
    drivetrain: Drivetrain
    body_type: BodyType
    price: Decimal
    vin: str
    plate_number: str | None
    first_registration_date: date | None
    first_registration_country: str | None
    current_registration_country: str | None
    vehicle_condition: VehicleCondition
    damage_status: DamageStatus
    steering: Steering
    seller_type: SellerType
    offer_type: OfferType
    contact_first_name: str
    contact_phone: str
    city: str
    voivodeship: str
    color: str | None
    seats: int | None
    doors: int | None
    equipment: list[str]
    description: str
    status: ListingStatus
    created_at: datetime
    updated_at: datetime
    images: list[ListingImageOut] = []

    model_config = {"from_attributes": True}

    @field_validator("equipment", mode="before")
    @classmethod
    def _current_equipment_codes(cls, value: list[str] | None) -> list[str]:
        # Stored listings may hold legacy equipment codes; clients only see current ones.
        return normalize_equipment(value or [])


class ListingListResponse(BaseModel):
    items: list[ListingOut]
    total: int
    page: int
    page_size: int


class PresignRequest(BaseModel):
    content_type: str


class PresignResponse(BaseModel):
    upload_url: str
    object_key: str
    public_url: str


class ConfirmImageRequest(BaseModel):
    object_key: str
    content_type: str
    is_primary: bool = False


class ListingFilters(BaseModel):
    """Search filters of GET /api/listings (query parameters). Unset fields do not filter.

    Matching per field is defined once in services.listings.apply_filters: catalog fields
    exactly (case-insensitive), free text by substring, `*_min`/`*_max` as inclusive ranges,
    equipment as "has all of".
    """

    make: str | None = None
    model: str | None = None
    generation: str | None = None
    year_min: int | None = None
    year_max: int | None = None
    price_min: Decimal | None = None
    price_max: Decimal | None = None
    fuel: Fuel | None = None
    mileage_min: int | None = None
    mileage_max: int | None = None
    engine_capacity_cc_min: int | None = None
    engine_capacity_cc_max: int | None = None
    engine_power_hp_min: int | None = None
    engine_power_hp_max: int | None = None
    transmission: Transmission | None = None
    drivetrain: Drivetrain | None = None
    body_type: BodyType | None = None
    vin: str | None = None
    plate_number: str | None = None
    first_registration_date_min: date | None = None
    first_registration_date_max: date | None = None
    first_registration_country: str | None = None
    current_registration_country: str | None = None
    vehicle_condition: VehicleCondition | None = None
    damage_status: DamageStatus | None = None
    steering: Steering | None = None
    seller_type: SellerType | None = None
    offer_type: OfferType | None = None
    city: str | None = None
    voivodeship: str | None = None
    title: str | None = None
    color: str | None = None
    seats: int | None = None
    doors: int | None = None
    equipment: list[str] | None = None


class ListingSearchParams(ListingFilters):
    """All query parameters of GET /api/listings: filters plus paging and ordering."""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    sort: str | None = Field(
        default=None, description="price|year|mileage|created_at + _asc|_desc (default created_at_desc)"
    )
