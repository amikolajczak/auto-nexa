"""Map free-text / partial answers onto catalog values for sell-flow fields."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from app.catalog import constants as C
from app.catalog.loader import list_generations, list_makes, list_models

# value → (pl_label, en_label)
_ENUM_LABELS: dict[str, dict[str, tuple[str, str]]] = {
    "fuel": {
        "petrol": ("Benzyna", "Petrol"),
        "diesel": ("Diesel", "Diesel"),
        "hybrid": ("Hybryda", "Hybrid"),
        "electric": ("Elektryczny", "Electric"),
        "lpg": ("LPG", "LPG"),
        "cng": ("CNG", "CNG"),
    },
    "transmission": {
        "manual": ("Manualna", "Manual"),
        "automatic": ("Automatyczna", "Automatic"),
    },
    "drivetrain": {
        "fwd": ("Na przód", "Front-wheel drive"),
        "rwd": ("Na tył", "Rear-wheel drive"),
        "awd": ("4x4", "4x4"),
    },
    "body_type": {
        "sedan": ("Sedan", "Sedan"),
        "hatchback": ("Hatchback", "Hatchback"),
        "kombi": ("Kombi", "Estate"),
        "suv": ("SUV", "SUV"),
        "van": ("Van", "Van"),
        "coupe": ("Coupe", "Coupe"),
        "cabriolet": ("Kabriolet", "Convertible"),
        "pickup": ("Pickup", "Pickup"),
        "minivan": ("Minivan", "Minivan"),
    },
    "vehicle_condition": {
        "new": ("Nowy", "New"),
        "used": ("Używany", "Used"),
    },
    "damage_status": {
        "undamaged": ("Nieuszkodzony", "Undamaged"),
        "damaged": ("Uszkodzony", "Damaged"),
    },
    "steering": {
        "lhd": ("Po lewej", "Left-hand drive"),
        "rhd": ("Po prawej", "Right-hand drive"),
    },
    "seller_type": {
        "private": ("Osoba prywatna", "Private"),
        "company": ("Firma", "Company"),
    },
    "offer_type": {
        "sale": ("Sprzedaż", "Sale"),
        "leasing": ("Leasing", "Leasing"),
    },
}

# Extra aliases (normalized) → canonical value, per field
_ALIASES: dict[str, dict[str, str]] = {
    "fuel": {
        "benzyna": "petrol",
        "benzynowy": "petrol",
        "gasoline": "petrol",
        "pb": "petrol",
        "olej": "diesel",
        "on": "diesel",
        "hybryda": "hybrid",
        "hev": "hybrid",
        "phev": "hybrid",
        "elektryk": "electric",
        "ev": "electric",
        "gaz": "lpg",
    },
    "transmission": {
        "manualna": "manual",
        "manuał": "manual",
        "manual": "manual",
        "mt": "manual",
        "automat": "automatic",
        "automatyczna": "automatic",
        "automatic": "automatic",
        "at": "automatic",
        "dsg": "automatic",
        "cvt": "automatic",
    },
    "drivetrain": {
        "przod": "fwd",
        "na przod": "fwd",
        "przód": "fwd",
        "fwd": "fwd",
        "2wd": "fwd",
        "tyl": "rwd",
        "tył": "rwd",
        "na tyl": "rwd",
        "rwd": "rwd",
        "awd": "awd",
        "4x4": "awd",
        "4wd": "awd",
        "quattro": "awd",
        "xdrive": "awd",
        "naped na 4": "awd",
    },
    "vehicle_condition": {
        "nowy": "new",
        "nowe": "new",
        "uzywany": "used",
        "używany": "used",
        "uzywane": "used",
    },
    "damage_status": {
        "nieuszkodzony": "undamaged",
        "bezwypadkowy": "undamaged",
        "uszkodzony": "damaged",
        "powypadkowy": "damaged",
    },
    "steering": {
        "lewa": "lhd",
        "lewostronna": "lhd",
        "prawa": "rhd",
        "prawostronna": "rhd",
    },
    "seller_type": {
        "prywatny": "private",
        "osoba": "private",
        "prywatna": "private",
        "dealer": "company",
        "komis": "company",
        "firma": "company",
    },
    "offer_type": {
        "sprzedaz": "sale",
        "sprzedaż": "sale",
        "sprzedam": "sale",
    },
}

_STRING_LIST_FIELDS = {
    "first_registration_country": C.COUNTRIES,
    "current_registration_country": C.COUNTRIES,
    "voivodeship": C.VOIVODESHIPS,
    "color": C.COLORS,
}

_CATALOG_FIELDS = frozenset(
    {
        "make",
        "model",
        "generation",
        "fuel",
        "transmission",
        "drivetrain",
        "body_type",
        "vehicle_condition",
        "damage_status",
        "steering",
        "seller_type",
        "offer_type",
        *_STRING_LIST_FIELDS,
    }
)


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s.casefold().strip())


def choices_for_field(field: str, draft: dict[str, Any] | None, *, lang: str = "pl") -> list[str]:
    """Human-readable option labels to show the user (canonical values for make/model/generation)."""
    draft = draft or {}
    en = (lang or "pl").lower().startswith("en")

    if field == "make":
        return list_makes()
    if field == "model":
        make = draft.get("make")
        return list_models(str(make)) if make else []
    if field == "generation":
        make, model = draft.get("make"), draft.get("model")
        if make and model:
            return list_generations(str(make), str(model))
        return []
    if field in _ENUM_LABELS:
        labels = _ENUM_LABELS[field]
        return [labels[v][1 if en else 0] for v in labels]
    if field in _STRING_LIST_FIELDS:
        return list(_STRING_LIST_FIELDS[field])
    return []


def format_choices(choices: list[str], *, limit: int = 12) -> str:
    if not choices:
        return ""
    shown = choices[:limit]
    text = ", ".join(shown)
    if len(choices) > limit:
        text += f" (+{len(choices) - limit})"
    return text


def resolve_value(field: str, raw: Any, draft: dict[str, Any] | None = None) -> Any:
    """Return canonical catalog value for raw input, or None if no confident match."""
    if raw is None or raw == "":
        return None
    if field not in _CATALOG_FIELDS:
        return raw
    text = str(raw).strip()
    if not text:
        return None
    draft = draft or {}

    if field == "make":
        return _match_string(text, list_makes())
    if field == "model":
        make = draft.get("make")
        options = list_models(str(make)) if make else []
        return _match_string(text, options) if options else text
    if field == "generation":
        make, model = draft.get("make"), draft.get("model")
        options = list_generations(str(make), str(model)) if make and model else []
        return _match_string(text, options) if options else text
    if field in _ENUM_LABELS:
        return _match_enum(field, text)
    if field in _STRING_LIST_FIELDS:
        return _match_string(text, _STRING_LIST_FIELDS[field])
    return text


def normalize_draft_dict(data: dict[str, Any]) -> dict[str, Any]:
    """Resolve all catalog fields in a draft dict (in dependency order)."""
    out = dict(data)
    for field in (
        "make",
        "model",
        "generation",
        "fuel",
        "transmission",
        "drivetrain",
        "body_type",
        "vehicle_condition",
        "damage_status",
        "steering",
        "seller_type",
        "offer_type",
        "first_registration_country",
        "current_registration_country",
        "voivodeship",
        "color",
    ):
        if out.get(field) in (None, ""):
            continue
        resolved = resolve_value(field, out[field], out)
        if resolved is None:
            # Ambiguous / unknown catalog answer — drop so we ask again with choices
            if field in _CATALOG_FIELDS:
                out[field] = None
        else:
            out[field] = resolved
    # Drop nonsensical optional counts (LLM / scroll-wheel on number inputs).
    for field, lo, hi in (("doors", 1, 10), ("seats", 1, 20)):
        raw = out.get(field)
        if raw in (None, ""):
            continue
        try:
            n = int(raw)
        except (TypeError, ValueError):
            out[field] = None
            continue
        if n < lo or n > hi:
            out[field] = None
        else:
            out[field] = n
    return out


def catalog_hint_for_prompt(draft: dict[str, Any] | None) -> str:
    """Short hint for the LLM about allowed values given current draft."""
    draft = draft or {}
    parts: list[str] = []
    makes = list_makes()
    if makes:
        # Include the full make list — truncating hid brands like Seat past the alphabet cut.
        parts.append(f"makes={makes}")
    make = draft.get("make")
    if make:
        models = list_models(str(make))
        if models:
            parts.append(f"models_for_{make}={models}")
        model = draft.get("model")
        if model:
            gens = list_generations(str(make), str(model))
            if gens:
                parts.append(f"generations_for_{make}_{model}={gens}")
    for field, labels in _ENUM_LABELS.items():
        parts.append(f"{field}_values={list(labels.keys())}")
    parts.append(f"voivodeships={C.VOIVODESHIPS}")
    parts.append(f"countries={C.COUNTRIES}")
    return "Allowed catalog values (use exact strings for make/model/generation): " + "; ".join(parts)


def infer_generation_from_text(text: str, make: str, model: str) -> str | None:
    """The catalog generation of make/model whose code the text names ("Golf VII", "serii 3 F30").

    Codes are matched as whole words with their case, so "VII" does not match "VIII" and
    the English "I" is not read as generation I; one-letter codes are skipped for that reason.
    The year is never used: generations overlap, so a year alone does not name one.
    """
    if not text:
        return None
    hits = []
    for label in list_generations(make, model):
        code = label.split("(")[0].strip()
        if len(code) > 1 and re.search(rf"(?<![A-Za-z0-9]){re.escape(code)}(?![A-Za-z0-9])", text):
            hits.append(label)
    return hits[0] if len(hits) == 1 else None


def infer_make_model_from_text(text: str, draft: dict[str, Any] | None = None) -> dict[str, str]:
    """Heuristic: pull make/model from free text when the LLM/stub left them empty."""
    if not text or not str(text).strip():
        return {}
    draft = draft or {}
    folded = _fold(str(text))
    out: dict[str, str] = {}
    make = draft.get("make")
    model = draft.get("model")

    def _has_token(token: str) -> bool:
        t = _fold(token)
        if not t:
            return False
        return re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", folded) is not None

    if not make:
        for name in sorted(list_makes(), key=lambda m: len(_fold(m)), reverse=True):
            if _has_token(name):
                out["make"] = name
                make = name
                break

    if make and not model:
        for name in sorted(list_models(str(make)), key=lambda m: len(_fold(m)), reverse=True):
            if _has_token(name):
                out["model"] = name
                break
    elif not make and not model:
        from app.catalog.loader import load_vehicle_catalog

        hits: list[tuple[str, str]] = []
        for m in load_vehicle_catalog()["makes"]:
            for mod in m["models"]:
                if _has_token(mod["name"]):
                    hits.append((m["name"], mod["name"]))
        # Prefer unique model name across catalog (e.g. Altea → Seat)
        unique_models = {h[1].casefold(): h for h in hits}
        if len(hits) == 1:
            out["make"], out["model"] = hits[0]
        elif len(unique_models) == 1 and len(hits) >= 1:
            # same model string under one make only after dedupe by model name
            only = next(iter(unique_models.values()))
            # ensure model name appears under exactly one make
            makes_for = {h[0] for h in hits if h[1].casefold() == only[1].casefold()}
            if len(makes_for) == 1:
                out["make"], out["model"] = only

    return out


def _match_enum(field: str, text: str) -> str | None:
    folded = _fold(text)
    labels = _ENUM_LABELS[field]
    # Exact value or either language label
    for value, (pl, en) in labels.items():
        if folded in {_fold(value), _fold(pl), _fold(en)}:
            return value
    aliases = _ALIASES.get(field, {})
    if folded in aliases:
        return aliases[folded]
    # Unique substring against value + labels + aliases
    candidates: list[str] = []
    for value, (pl, en) in labels.items():
        keys = {_fold(value), _fold(pl), _fold(en)}
        if any(folded in k or k in folded for k in keys if k):
            candidates.append(value)
    for alias, value in aliases.items():
        if folded in alias or alias in folded:
            candidates.append(value)
    unique = list(dict.fromkeys(candidates))
    if len(unique) == 1:
        return unique[0]
    return None


def _match_string(text: str, options: list[str]) -> str | None:
    if not options:
        return None
    folded = _fold(text)
    # Exact
    for opt in options:
        if _fold(opt) == folded:
            return opt
    # Unique startswith / contained token (e.g. "III" → "III (2012-2020)")
    starts = [opt for opt in options if _fold(opt).startswith(folded) or folded.startswith(_fold(opt))]
    if len(starts) == 1:
        return starts[0]
    contains = [opt for opt in options if folded in _fold(opt) or _fold(opt) in folded]
    if len(contains) == 1:
        return contains[0]
    # Match by roman numeral or code before parenthesis: "III" / "G20"
    token = folded.split("(")[0].strip()
    if token and token != folded:
        by_token = [opt for opt in options if _fold(opt).split("(")[0].strip() == token]
        if len(by_token) == 1:
            return by_token[0]
    by_token2 = [opt for opt in options if _fold(opt).split("(")[0].strip() == folded]
    if len(by_token2) == 1:
        return by_token2[0]
    # Year: prefer generation whose range starts with that year, e.g. 2012 → "III (2012-2020)"
    years = re.findall(r"((?:19|20)\d{2})", text)
    if years:
        y = years[0]
        start_hits = [opt for opt in options if f"({y}-" in opt or f"({y})" in opt]
        if len(start_hits) == 1:
            return start_hits[0]
        year_hits = [opt for opt in options if y in opt]
        if len(year_hits) == 1:
            return year_hits[0]
    return None
