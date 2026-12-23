"""The copilot's contract with a language model (ADR 0009).

The model does exactly four things, each with a typed result:

- classify the user's intent              -> Intent
- extract listing facts from a message    -> ListingFacts
- extract search filters from a message   -> FilterExtraction
- answer a question from given passages   -> str (plain text, cites passages as [n])

Everything the user sees besides knowledge-base answers (follow-up questions, confirmations)
is produced by code from these results, not written by the model. Implementations:
AnthropicCopilotModel (structured outputs) and OfflineCopilotModel (keyword heuristics).

All operations are coroutines (ADR 0011): a turn waits seconds on the model, and awaiting
frees the worker for other requests. `answer` can stream: it passes text to `on_text` as it
is generated and still returns the complete answer.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from app.domain.enums import (
    BodyType,
    DamageStatus,
    Drivetrain,
    Fuel,
    OfferType,
    SellerType,
    Steering,
    Transmission,
    VehicleCondition,
)


class Intent(StrEnum):
    SELL = "sell_listing"
    BUY = "buy_search"
    KNOWLEDGE = "knowledge_rag"
    OTHER = "other"


@dataclass(frozen=True)
class ChatTurn:
    role: Literal["user", "assistant"]
    content: str


class IntentDecision(BaseModel):
    intent: Intent = Field(
        description=(
            "sell_listing: the user wants to sell a car or is answering a question about the car being listed. "
            "buy_search: the user describes a car they want to find or buy. "
            "knowledge_rag: a question about how the marketplace works (rules, listing, photos, data, terms). "
            "other: anything else, including thanks, greetings and closing remarks that state no car details, "
            "even in the middle of a listing or search conversation."
        )
    )


class ListingFacts(BaseModel):
    """Facts about the car being sold that the user stated. Unknown facts stay null."""

    make: str | None = Field(default=None, description="Brand exactly as listed in the catalog")
    model: str | None = Field(default=None, description="Model exactly as listed in the catalog for the make")
    generation: str | None = Field(
        default=None,
        description=(
            "The generation the user named, in any form ('VII', 'F30', 'Mk7'), in the catalog spelling when "
            "it matches one, e.g. 'III (2012-2020)'. Null when they gave only the year: generations overlap"
        ),
    )
    year: int | None = Field(default=None, description="Production year")
    mileage: int | None = Field(default=None, description="Odometer reading in kilometres")
    fuel: Fuel | None = None
    engine_capacity_cc: int | None = Field(
        default=None, description="Displacement in cm3 as stated, '2.0' means 2000; null for electric"
    )
    engine_power_hp: int | None = Field(default=None, description="Power in horsepower")
    transmission: Transmission | None = None
    drivetrain: Drivetrain | None = None
    body_type: BodyType | None = None
    price: int | None = Field(
        default=None,
        description=(
            "The price the seller asks for the car now, in PLN, as a whole number. Not what they paid "
            "for it or any other amount they mention; null if they have not named an asking price"
        ),
    )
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
    voivodeship: str | None = Field(default=None, description="Polish voivodeship in lowercase Polish")
    color: str | None = None
    seats: int | None = None
    doors: int | None = None
    description: str | None = Field(default=None, description="Free-text description, only if the user wrote one")


class FilterExtraction(BaseModel):
    """Search criteria the user stated. Unstated criteria stay null."""

    make: str | None = Field(default=None, description="Brand exactly as listed in the catalog")
    model: str | None = Field(default=None, description="Model exactly as listed in the catalog for the make")
    fuel: Fuel | None = None
    body_type: BodyType | None = None
    transmission: Transmission | None = None
    drivetrain: Drivetrain | None = None
    vehicle_condition: VehicleCondition | None = None
    year_min: int | None = None
    year_max: int | None = None
    price_min: int | None = Field(default=None, description="PLN")
    price_max: int | None = Field(default=None, description="PLN; 'up to 100k' means 100000")
    mileage_max: int | None = Field(default=None, description="Kilometres")
    engine_power_hp_min: int | None = None
    city: str | None = None
    voivodeship: str | None = None


class LLMError(Exception):
    """The model could not produce a usable result."""


class LLMUnavailable(LLMError):
    """Transient: network, timeout, rate limit, overload or spending limit. Worth retrying later."""

    def __init__(self, message: str, retry_after_seconds: int = 30) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class LLMRefused(LLMError):
    """The model declined the request (stop_reason "refusal")."""


class LLMOutputError(LLMError):
    """The response was cut off or did not match the schema. Not retried automatically."""


TextSink = Callable[[str], Awaitable[None]]
"""Receives pieces of an answer as they are generated (see CopilotModel.answer)."""


class CopilotModel(Protocol):
    async def classify(self, message: str, history: list[ChatTurn], lang: str) -> Intent: ...

    async def extract_listing(
        self, message: str, history: list[ChatTurn], draft: dict[str, object], catalog_hint: str, lang: str
    ) -> ListingFacts: ...

    async def extract_filters(
        self, message: str, history: list[ChatTurn], catalog_hint: str, lang: str
    ) -> FilterExtraction: ...

    async def answer(self, question: str, passages: str, lang: str, on_text: TextSink | None = None) -> str: ...
