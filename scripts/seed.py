"""Seed demo user, listings, placeholder images, and knowledge index."""

from __future__ import annotations

import io
import logging
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

from PIL import Image
from sqlalchemy import select

# Local: repo/backend; Docker: code mounted at /app
_root = Path(__file__).resolve().parents[1]
_backend = _root / "backend"
sys.path.insert(0, str(_backend if _backend.exists() else _root))

from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.listing import Listing, ListingImage  # noqa: E402
from app.models.user import User  # noqa: E402
from app.rag.ingest import reindex_knowledge  # noqa: E402
from app.services.storage import get_storage  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("seed")

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo12345"

_DEFAULTS = {
    "transmission": "manual",
    "drivetrain": "fwd",
    "body_type": "hatchback",
    "first_registration_country": "Polska",
    "current_registration_country": "Polska",
    "vehicle_condition": "used",
    "damage_status": "undamaged",
    "steering": "lhd",
    "seller_type": "private",
    "offer_type": "sale",
    "contact_first_name": "Demo",
    "contact_phone": "+48123456789",
    "equipment": ["abs", "ac_manual", "bluetooth"],
}


def _row(**kwargs):
    data = {**_DEFAULTS, **kwargs}
    if "first_registration_date" not in data:
        data["first_registration_date"] = date(data["year"], 6, 15)
    return data


SAMPLE_LISTINGS = [
    _row(
        title="Seat Altea 1.9 TDI",
        make="Seat",
        model="Altea",
        generation="I (2004-2015)",
        year=2012,
        mileage=180000,
        fuel="diesel",
        engine_capacity_cc=1896,
        engine_power_hp=105,
        body_type="van",
        price=Decimal("19000"),
        vin="VSSZZZ1PZCR012345",
        plate_number="WZ 12345",
        city="Warszawa",
        voivodeship="mazowieckie",
        color="szary",
        seats=5,
        doors=5,
        description="Zadbany van rodzinny, serwisowany w ASO.",
    ),
    _row(
        title="Toyota Corolla Hybrid",
        make="Toyota",
        model="Corolla",
        generation="E210 (2018-)",
        year=2021,
        mileage=45000,
        fuel="hybrid",
        engine_capacity_cc=1798,
        engine_power_hp=122,
        transmission="automatic",
        price=Decimal("89000"),
        vin="JTNB11HK503012345",
        plate_number="KR 54321",
        city="Kraków",
        voivodeship="małopolskie",
        color="biały",
        seats=5,
        doors=4,
        description="Jeden właściciel, niski przebieg.",
        equipment=["abs", "ac_automatic", "navigation", "bluetooth", "seats_fabric"],
    ),
    _row(
        title="BMW 320d",
        make="BMW",
        model="320d",
        generation="G20 (2018-)",
        year=2019,
        mileage=98000,
        fuel="diesel",
        engine_capacity_cc=1995,
        engine_power_hp=190,
        transmission="automatic",
        drivetrain="rwd",
        body_type="sedan",
        price=Decimal("95000"),
        vin="WBA8E9C50HK123456",
        plate_number="PO 99887",
        city="Poznań",
        voivodeship="wielkopolskie",
        color="czarny",
        seats=5,
        doors=4,
        description="Pakiet M, skóra, nawigacja.",
        equipment=["abs", "seats_leather", "navigation", "lights_led", "ac_dual_zone"],
    ),
    _row(
        title="Volkswagen Golf 1.5 TSI",
        make="Volkswagen",
        model="Golf",
        generation="VIII (2019-)",
        year=2020,
        mileage=72000,
        fuel="petrol",
        engine_capacity_cc=1498,
        engine_power_hp=130,
        price=Decimal("72000"),
        vin="WVWZZZ1KZAW123456",
        plate_number="GD 11223",
        city="Gdańsk",
        voivodeship="pomorskie",
        description="Benzyna, idealny do miasta.",
    ),
    _row(
        title="Audi A4 Avant",
        make="Audi",
        model="A4",
        generation="B9 (2015-2023)",
        year=2018,
        mileage=140000,
        fuel="diesel",
        engine_capacity_cc=1968,
        engine_power_hp=190,
        transmission="automatic",
        drivetrain="awd",
        body_type="kombi",
        price=Decimal("85000"),
        vin="WAUZZZ8K9JA123456",
        plate_number="DW 44556",
        city="Wrocław",
        voivodeship="dolnośląskie",
        description="Kombi, hak, pełna historia.",
        equipment=["abs", "tow_hitch", "navigation", "parking_sensors_rear", "camera_rear"],
    ),
    _row(
        title="Skoda Octavia 1.4 TSI",
        make="Skoda",
        model="Octavia",
        generation="IV (2019-)",
        year=2022,
        mileage=30000,
        fuel="petrol",
        engine_capacity_cc=1395,
        engine_power_hp=150,
        body_type="kombi",
        price=Decimal("98000"),
        vin="TMBJJ7NE5N0123456",
        plate_number="WA 77889",
        city="Warszawa",
        voivodeship="mazowieckie",
        description="Gwarancja do 2027.",
    ),
    _row(
        title="Opel Astra",
        make="Opel",
        model="Astra",
        generation="K (2015-2021)",
        year=2016,
        mileage=160000,
        fuel="petrol",
        engine_capacity_cc=1399,
        engine_power_hp=125,
        price=Decimal("28000"),
        vin="W0L0AHL48BG123456",
        plate_number="LU 33445",
        city="Lublin",
        voivodeship="lubelskie",
        description="Ekonomiczna benzyna.",
    ),
    _row(
        title="Ford Focus 2.0 TDCi",
        make="Ford",
        model="Focus",
        generation="III (2010-2018)",
        year=2017,
        mileage=155000,
        fuel="diesel",
        engine_capacity_cc=1997,
        engine_power_hp=150,
        price=Decimal("32000"),
        vin="WF0AXXWPCAHM12345",
        plate_number="SZ 55667",
        city="Szczecin",
        voivodeship="zachodniopomorskie",
        description="Diesel, dobre spalanie.",
    ),
    _row(
        title="Toyota Yaris",
        make="Toyota",
        model="Yaris",
        generation="XP210 (2020-)",
        year=2020,
        mileage=60000,
        fuel="petrol",
        engine_capacity_cc=1490,
        engine_power_hp=125,
        price=Decimal("52000"),
        vin="VNKKT3D340A123456",
        plate_number="KN 88990",
        city="Katowice",
        voivodeship="śląskie",
        description="Miejski, niezawodny.",
    ),
    _row(
        title="BMW X1",
        make="BMW",
        model="X1",
        generation="F48 (2015-2022)",
        year=2021,
        mileage=40000,
        fuel="petrol",
        engine_capacity_cc=1998,
        engine_power_hp=192,
        transmission="automatic",
        drivetrain="awd",
        body_type="suv",
        price=Decimal("145000"),
        vin="WBXHT3C00M5J12345",
        plate_number="BI 22334",
        city="Białystok",
        voivodeship="podlaskie",
        seller_type="company",
        description="SUV, bogate wyposażenie.",
        equipment=["abs", "seats_leather", "seats_heated", "navigation", "keyless", "ac_automatic"],
    ),
]


def _jpeg_bytes(color: tuple[int, int, int], label: str) -> bytes:
    img = Image.new("RGB", (640, 400), color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


def main() -> None:
    storage = get_storage()
    storage.ensure_bucket()
    db = SessionLocal()
    try:
        user = db.scalars(select(User).where(User.email == DEMO_EMAIL)).first()
        if not user:
            user = User(
                email=DEMO_EMAIL,
                password_hash=hash_password(DEMO_PASSWORD),
                first_name="Demo",
                last_name="User",
                phone="+48123456789",
                email_verified=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            logger.info("Created demo user %s / %s", DEMO_EMAIL, DEMO_PASSWORD)
        else:
            if not user.email_verified:
                user.email_verified = True
                user.first_name = user.first_name or "Demo"
                user.last_name = user.last_name or "User"
                user.phone = user.phone or "+48123456789"
                db.commit()
            logger.info("Demo user already exists")

        existing = db.scalar(select(Listing.id).limit(1))
        if existing:
            logger.info("Listings already seeded — skipping listings")
        else:
            colors = [
                (30, 64, 175),
                (15, 118, 110),
                (127, 29, 29),
                (55, 48, 163),
                (21, 128, 61),
                (180, 83, 9),
                (71, 85, 105),
                (14, 116, 144),
                (124, 58, 237),
                (190, 24, 93),
            ]
            cars_root = Path("/app/assets/seed_cars")
            if not cars_root.is_dir():
                cars_root = _root / "assets" / "seed_cars"
            for idx, sample in enumerate(SAMPLE_LISTINGS):
                listing = Listing(owner_id=user.id, status="active", **sample)
                db.add(listing)
                db.flush()
                photo_dir = cars_root / f"{sample['make']}_{sample['model']}"
                photos = sorted(photo_dir.glob("*.jpg")) if photo_dir.is_dir() else []
                if photos:
                    for pidx, path in enumerate(photos[:5]):
                        key = f"listings/{listing.id}/seed_{path.name}"
                        storage.put_bytes(key, path.read_bytes(), "image/jpeg")
                        db.add(
                            ListingImage(
                                listing_id=listing.id,
                                object_key=key,
                                content_type="image/jpeg",
                                sort_order=pidx,
                                is_primary=pidx == 0,
                            )
                        )
                else:
                    key = f"listings/{listing.id}/seed_primary.jpg"
                    storage.put_bytes(key, _jpeg_bytes(colors[idx % len(colors)], sample["title"]), "image/jpeg")
                    db.add(
                        ListingImage(
                            listing_id=listing.id,
                            object_key=key,
                            content_type="image/jpeg",
                            sort_order=0,
                            is_primary=True,
                        )
                    )
            db.commit()
            logger.info("Seeded %s listings", len(SAMPLE_LISTINGS))

        try:
            result = reindex_knowledge(db)
            logger.info("Knowledge reindexed: %s", result)
        except Exception as exc:
            logger.warning("Knowledge reindex skipped: %s", exc)
    finally:
        db.close()


if __name__ == "__main__":
    main()
