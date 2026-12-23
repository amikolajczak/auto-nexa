from datetime import date
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


def _empty_to_none(v: Any) -> Any:
    if v == "" or v is None:
        return None
    return v


class ListingDraft(BaseModel):
    title: str | None = None
    make: str | None = None
    model: str | None = None
    generation: str | None = None
    year: int | None = None
    mileage: int | None = None
    fuel: str | None = None
    engine_capacity_cc: int | None = None
    engine_power_hp: int | None = None
    transmission: str | None = None
    drivetrain: str | None = None
    body_type: str | None = None
    price: Decimal | None = None
    vin: str | None = None
    plate_number: str | None = None
    first_registration_date: date | None = None
    first_registration_country: str | None = None
    current_registration_country: str | None = None
    vehicle_condition: str | None = None
    damage_status: str | None = None
    steering: str | None = None
    seller_type: str | None = None
    offer_type: str | None = None
    city: str | None = None
    voivodeship: str | None = None
    description: str | None = None
    color: str | None = None
    seats: int | None = None
    doors: int | None = None
    equipment: list[str] | None = None

    @field_validator("first_registration_date", mode="before")
    @classmethod
    def blank_date(cls, v: Any) -> Any:
        return _empty_to_none(v)

    @field_validator(
        "year",
        "mileage",
        "engine_capacity_cc",
        "engine_power_hp",
        "price",
        "seats",
        "doors",
        mode="before",
    )
    @classmethod
    def blank_numbers(cls, v: Any) -> Any:
        return _empty_to_none(v)

    @model_validator(mode="before")
    @classmethod
    def blank_strings(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        return {k: (_empty_to_none(v) if isinstance(v, str) else v) for k, v in data.items()}


class SearchFilters(BaseModel):
    make: str | None = None
    model: str | None = None
    generation: str | None = None
    year_min: int | None = None
    year_max: int | None = None
    price_min: Decimal | None = None
    price_max: Decimal | None = None
    fuel: str | None = None
    mileage_min: int | None = None
    mileage_max: int | None = None
    engine_capacity_cc_min: int | None = None
    engine_capacity_cc_max: int | None = None
    engine_power_hp_min: int | None = None
    engine_power_hp_max: int | None = None
    transmission: str | None = None
    drivetrain: str | None = None
    body_type: str | None = None
    vin: str | None = None
    plate_number: str | None = None
    first_registration_date_min: date | None = None
    first_registration_date_max: date | None = None
    first_registration_country: str | None = None
    current_registration_country: str | None = None
    vehicle_condition: str | None = None
    damage_status: str | None = None
    steering: str | None = None
    seller_type: str | None = None
    offer_type: str | None = None
    city: str | None = None
    voivodeship: str | None = None
    title: str | None = None
    color: str | None = None
    seats: int | None = None
    doors: int | None = None
    equipment: list[str] | None = None


class CopilotTurnRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    # The thread to continue, as returned by the previous turn; omit to start a new one.
    # The server keeps the conversation itself (ADR 0010).
    thread_id: UUID | None = None
    draft: ListingDraft | None = None
    # UI language: assistant_message should match (pl | en)
    lang: str = Field(default="pl", pattern="^(pl|en)$")


class SourceRef(BaseModel):
    # Passage number in the context given to the model; answers cite it as [ref].
    ref: int
    document_id: int
    title: str
    heading: str | None = None
    excerpt: str


class CopilotTurnResponse(BaseModel):
    # Send back with the next turn. May differ from the requested id (see open_thread).
    thread_id: UUID
    intent: str
    assistant_message: str
    listing_draft: ListingDraft | None = None
    filters: SearchFilters | None = None
    missing_fields: list[str] = Field(default_factory=list)
    sources: list[SourceRef] = Field(default_factory=list)
    # Language of a knowledge-base answer (the question's, if detected). When it differs
    # from the UI language, the client offers to switch the UI (see ADR 0005).
    answer_language: Literal["pl", "en"] | None = None
    latency_ms: int | None = None
