"""Closed value sets for listing fields.

Single source of truth: API schemas validate against these, catalog options are derived from
them, and tests check that the database CHECK constraints allow exactly these values.
StrEnum keeps the stored and serialised value a plain string ("petrol").
"""

from enum import StrEnum


class Fuel(StrEnum):
    PETROL = "petrol"
    DIESEL = "diesel"
    HYBRID = "hybrid"
    ELECTRIC = "electric"
    LPG = "lpg"
    CNG = "cng"


class Transmission(StrEnum):
    MANUAL = "manual"
    AUTOMATIC = "automatic"


class Drivetrain(StrEnum):
    FWD = "fwd"
    RWD = "rwd"
    AWD = "awd"


class BodyType(StrEnum):
    SEDAN = "sedan"
    HATCHBACK = "hatchback"
    KOMBI = "kombi"
    SUV = "suv"
    VAN = "van"
    COUPE = "coupe"
    CABRIOLET = "cabriolet"
    PICKUP = "pickup"
    MINIVAN = "minivan"


class VehicleCondition(StrEnum):
    NEW = "new"
    USED = "used"


class DamageStatus(StrEnum):
    UNDAMAGED = "undamaged"
    DAMAGED = "damaged"


class Steering(StrEnum):
    LHD = "lhd"
    RHD = "rhd"


class SellerType(StrEnum):
    PRIVATE = "private"
    COMPANY = "company"


class OfferType(StrEnum):
    SALE = "sale"
    LEASING = "leasing"


class ListingStatus(StrEnum):
    ACTIVE = "active"  # visible in search
    CLOSED = "closed"  # withdrawn by the seller; kept for the seller's history


def values(enum: type[StrEnum]) -> list[str]:
    return [member.value for member in enum]
