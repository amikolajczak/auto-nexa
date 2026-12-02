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


def format_field_list(lang: str | None, fields: list[str]) -> str:
    return ", ".join(field_label(lang, f) for f in fields)


def language_instruction(lang: str | None) -> str:
    if normalize_lang(lang) == "en":
        return (
            "Write the assistant_message field in English. "
            "When asking for missing listing fields, use plain English labels "
            "(e.g. drivetrain, mileage), never raw JSON keys. "
            "Keep structured field values (fuel codes, etc.) unchanged."
        )
    return (
        "Write the assistant_message field in Polish. "
        "When asking for missing listing fields, use Polish labels "
        "(e.g. napęd, przebieg), never English JSON keys like drivetrain. "
        "Keep structured field values (fuel codes, etc.) unchanged."
    )


def msg(lang: str | None, key: str, **kwargs: str) -> str:
    code = normalize_lang(lang)
    table = _EN if code == "en" else _PL
    template = table.get(key) or _PL.get(key) or key
    return template.format(**kwargs) if kwargs else template


_PL = {
    "sell_ask": "Prawie gotowe. Podaj jeszcze: {field}.",
    "sell_ask_choices": "Prawie gotowe. Podaj jeszcze: {field}. Dostępne opcje: {choices}.",
    "sell_missing": "Brakuje pola: {field}. Podaj proszę {field}.",
    "sell_ready": "Draft oferty gotowy — sprawdź formularz i kliknij „Dodaj ofertę”.",
    "sell_stub_missing": "Uzupełniam formularz sprzedaży. Brakuje: {fields}",
    "sell_stub_ready": "Draft gotowy — sprawdź formularz.",
    "buy_applied": "Filtry zastosowane.",
    "buy_stub": "Ustawiam filtry wyszukiwania.",
    "other": "Mogę pomóc wystawić ofertę, ustawić filtry lub odpowiedzieć na FAQ.",
    "other_stub": "Mogę pomóc wystawić ofertę, ustawić filtry kupna albo odpowiedzieć na pytania z FAQ/regulaminu.",
    "rag_searching": "Szukam w bazie wiedzy…",
    "rag_empty": "Nie znalazłem relevantnych fragmentów w bazie wiedzy. Spróbuj inaczej sformułować pytanie.",
    "unsupported_language": "Asystent obsługuje język polski i angielski. Napisz, proszę, w jednym z nich.",
    "rag_offline": "Na podstawie dokumentacji: {excerpt}",
    "rag_sources": "(Źródła: {titles})",
    "claude_error": "Chwilowo nie mogę połączyć się z modelem AI. Spróbuj ponownie za chwilę.",
}

_EN = {
    "sell_ask": "Almost done. Please also provide: {field}.",
    "sell_ask_choices": "Almost done. Please also provide: {field}. Available options: {choices}.",
    "sell_missing": "Missing field: {field}. Please provide {field}.",
    "sell_ready": "Listing draft is ready — review the form and click “Publish listing”.",
    "sell_stub_missing": "Filling in the sell form. Still missing: {fields}",
    "sell_stub_ready": "Draft ready — check the form.",
    "buy_applied": "Filters applied.",
    "buy_stub": "Setting search filters.",
    "other": "I can help you list a car, set buy filters, or answer FAQ questions.",
    "other_stub": "I can help you create a listing, set buy filters, or answer FAQ/policy questions.",
    "rag_searching": "Searching the knowledge base…",
    "rag_empty": "I couldn’t find relevant knowledge base snippets. Try rephrasing your question.",
    "unsupported_language": "The assistant supports Polish and English. Please write in one of them.",
    "rag_offline": "Based on the docs: {excerpt}",
    "rag_sources": "(Sources: {titles})",
    "claude_error": "I can’t reach the AI model right now. Please try again in a moment.",
}
