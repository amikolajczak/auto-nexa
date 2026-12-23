"""Short copilot fallback strings keyed by UI language (pl | en)."""

from __future__ import annotations

# Machine keys → human labels shown when asking for missing sell fields.
_FIELD_LABELS_PL: dict[str, str] = {
    "make": "marka",
    "model": "model",
    "generation": "generacja",
    "year": "rok produkcji",
    "mileage": "przebieg (km)",
    "fuel": "paliwo",
    "engine_capacity_cc": "pojemność (cm³)",
    "engine_power_hp": "moc (KM)",
    "transmission": "skrzynia biegów",
    "drivetrain": "napęd",
    "body_type": "nadwozie",
    "price": "cena (PLN)",
    "vin": "VIN",
    "plate_number": "numer rejestracyjny",
    "first_registration_date": "data pierwszej rejestracji",
    "first_registration_country": "kraj pierwszej rejestracji",
    "current_registration_country": "kraj obecnej rejestracji",
    "vehicle_condition": "stan pojazdu (nowy/używany)",
    "damage_status": "status uszkodzeń",
    "steering": "strona kierownicy",
    "seller_type": "typ sprzedawcy",
    "offer_type": "typ oferty",
    "city": "miasto",
    "voivodeship": "województwo",
    "description": "opis",
    "title": "tytuł ogłoszenia",
    "color": "kolor",
    "seats": "liczba miejsc",
    "doors": "liczba drzwi",
}

_FIELD_LABELS_EN: dict[str, str] = {
    "make": "make",
    "model": "model",
    "generation": "generation",
    "year": "year",
    "mileage": "mileage (km)",
    "fuel": "fuel",
    "engine_capacity_cc": "engine capacity (cc)",
    "engine_power_hp": "power (hp)",
    "transmission": "transmission",
    "drivetrain": "drivetrain",
    "body_type": "body type",
    "price": "price (PLN)",
    "vin": "VIN",
    "plate_number": "plate number",
    "first_registration_date": "first registration date",
    "first_registration_country": "first registration country",
    "current_registration_country": "current registration country",
    "vehicle_condition": "vehicle condition (new/used)",
    "damage_status": "damage status",
    "steering": "steering side",
    "seller_type": "seller type",
    "offer_type": "offer type",
    "city": "city",
    "voivodeship": "voivodeship",
    "description": "description",
    "title": "listing title",
    "color": "color",
    "seats": "seats",
    "doors": "doors",
}


def normalize_lang(lang: str | None) -> str:
    return "en" if (lang or "pl").lower().startswith("en") else "pl"


def field_label(lang: str | None, field: str) -> str:
    code = normalize_lang(lang)
    table = _FIELD_LABELS_EN if code == "en" else _FIELD_LABELS_PL
    return table.get(field, field.replace("_", " "))


def msg(lang: str | None, key: str, **kwargs: str) -> str:
    code = normalize_lang(lang)
    table = _EN if code == "en" else _PL
    template = table.get(key) or _PL.get(key) or key
    return template.format(**kwargs) if kwargs else template


_PL = {
    "sell_ask": "Prawie gotowe. Podaj jeszcze: {field}.",
    "sell_ask_choices": "Prawie gotowe. Podaj jeszcze: {field}. Dostępne opcje: {choices}.",
    "sell_ready": "Draft oferty gotowy — sprawdź formularz i kliknij „Dodaj ofertę”.",
    "buy_applied": "Filtry zastosowane.",
    "buy_stub": "Ustawiam filtry wyszukiwania.",
    "other": "Mogę pomóc wystawić ofertę, ustawić filtry lub odpowiedzieć na FAQ.",
    "rag_empty": "Nie znalazłem relevantnych fragmentów w bazie wiedzy. Spróbuj inaczej sformułować pytanie.",
    "unsupported_language": "Asystent obsługuje język polski i angielski. Napisz, proszę, w jednym z nich.",
    "refused": (
        "Nie mogę pomóc w tej sprawie. Mogę wystawić ofertę, ustawić filtry albo odpowiedzieć na pytania o serwis."
    ),
    "rag_offline": "Na podstawie dokumentacji [1]: {excerpt}",
}

_EN = {
    "sell_ask": "Almost done. Please also provide: {field}.",
    "sell_ask_choices": "Almost done. Please also provide: {field}. Available options: {choices}.",
    "sell_ready": "Listing draft is ready — review the form and click “Publish listing”.",
    "buy_applied": "Filters applied.",
    "buy_stub": "Setting search filters.",
    "other": "I can help you list a car, set buy filters, or answer FAQ questions.",
    "rag_empty": "I couldn’t find relevant knowledge base snippets. Try rephrasing your question.",
    "unsupported_language": "The assistant supports Polish and English. Please write in one of them.",
    "refused": "I can’t help with that. I can create a listing, set search filters or answer questions about the site.",
    "rag_offline": "Based on the docs [1]: {excerpt}",
}
