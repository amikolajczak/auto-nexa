from typing import Any

from app.catalog.loader import list_generations
from app.catalog.resolve import (
    catalog_hint_for_prompt,
    choices_for_field,
    format_choices,
    infer_make_model_from_text,
    normalize_draft_dict,
)
from app.domain.enums import Fuel, VehicleCondition
from app.graphs.i18n_msgs import field_label, language_instruction, msg
from app.graphs.state import CopilotState
from app.llm.claude_client import claude_json, get_anthropic, stub_response
from app.schemas.copilot import ListingDraft, SearchFilters

REQUIRED_SELL_FIELDS = [
    "make",
    "model",
    "generation",
    "year",
    "mileage",
    "fuel",
    "engine_capacity_cc",
    "engine_power_hp",
    "transmission",
    "drivetrain",
    "body_type",
    "price",
    "vin",
    "first_registration_date",
    "first_registration_country",
    "current_registration_country",
    "vehicle_condition",
    "damage_status",
    "steering",
    "seller_type",
    "offer_type",
    "city",
    "voivodeship",
    "description",
    "title",
]


def route_intent(state: CopilotState) -> dict[str, Any]:
    conversation = state.get("conversation") or []
    history = "\n".join(f"{m.role}: {m.content}" for m in conversation[-6:])
    draft = state.get("draft")
    draft_json = draft.model_dump() if draft else {}
    hint = state.get("mode_hint") or ""
    lang = state.get("lang") or "pl"

    system = (
        "You are the router for an automotive marketplace copilot. "
        "Classify the user message into one intent: sell_listing, buy_search, knowledge_rag, other. "
        "For sell_listing extract listing fields. For buy_search extract filter fields. "
        "When the user answers a catalog field (make, model, generation, fuel, etc.), "
        "map their answer onto an exact allowed value from the catalog hint when possible "
        "(e.g. generation 'III' → 'III (2012-2020)' if that option exists). "
        "Always return JSON with keys: intent, assistant_message, listing_draft, missing_fields, filters. "
        f"{language_instruction(lang)}"
    )
    catalog_hint = catalog_hint_for_prompt(draft_json)
    user = (
        f"mode_hint={hint}\nui_lang={lang}\ncurrent_draft={draft_json}\n"
        f"{catalog_hint}\n"
        f"history:\n{history}\n\n"
        f"user_message: {state['message']}\n"
        "If sell_listing, missing_fields must list required keys still null among "
        f"{REQUIRED_SELL_FIELDS}."
    )
    schema = (
        '{"intent":"sell_listing|buy_search|knowledge_rag|other",'
        '"assistant_message":"string","listing_draft":{...}|null,'
        '"missing_fields":["vin"],"filters":{...}|null}'
    )
    if get_anthropic() is None:
        # Offline mode: heuristics must only see what the user wrote. The prompt above embeds
        # the catalog hint (every make and fuel), which the keyword matching would pick up.
        prior_user_turns = "\n".join(m.content for m in conversation[-6:] if m.role == "user")
        raw = stub_response(state["message"], lang=lang, context=prior_user_turns)
    else:
        raw = claude_json(system, user, schema, lang=lang)
    return {"raw": raw, "intent": raw.get("intent", "other")}


def merge_draft(existing: ListingDraft | None, incoming: dict | None) -> ListingDraft:
    base = existing.model_dump() if existing else {}
    if incoming:
        for k, v in incoming.items():
            if v is not None and v != "":
                base[k] = v
    base = normalize_draft_dict(base)
    return ListingDraft.model_validate(base)


def compute_missing(draft: ListingDraft) -> list[str]:
    """Required fields still empty, following the same conditional rules as ListingCreate."""
    data = draft.model_dump()
    not_applicable: set[str] = set()
    if data.get("fuel") == Fuel.ELECTRIC:
        not_applicable.add("engine_capacity_cc")
    if data.get("vehicle_condition") == VehicleCondition.NEW:
        not_applicable |= {"first_registration_date", "first_registration_country", "current_registration_country"}
    make, model = data.get("make"), data.get("model")
    if make and model and not list_generations(str(make), str(model)):
        not_applicable.add("generation")
    return [f for f in REQUIRED_SELL_FIELDS if f not in not_applicable and data.get(f) in (None, "")]


def emit_sell(state: CopilotState) -> dict[str, Any]:
    lang = state.get("lang") or "pl"
    raw = state.get("raw") or {}
    incoming = dict(raw.get("listing_draft") or {})
    # Fill make/model from the user message when the model omitted a catalog brand
    # (e.g. Seat was missing from a truncated makes hint).
    seed: dict[str, Any] = {}
    existing = state.get("draft")
    if existing:
        seed.update(existing.model_dump())
    seed.update({k: v for k, v in incoming.items() if v not in (None, "")})
    inferred = infer_make_model_from_text(state.get("message") or "", seed)
    for key, value in inferred.items():
        if incoming.get(key) in (None, ""):
            incoming[key] = value
    draft = merge_draft(state.get("draft"), incoming)
    missing = compute_missing(draft)
    if missing:
        ask = missing[0]
        label = field_label(lang, ask)
        choices = choices_for_field(ask, draft.model_dump(), lang=lang)
        choices_text = format_choices(choices)
        if choices_text:
            message = msg(lang, "sell_ask_choices", field=label, choices=choices_text)
        else:
            message = msg(lang, "sell_ask", field=label)
        return {
            "intent": "sell_listing",
            "listing_draft": draft,
            "missing_fields": missing,
            "assistant_message": message,
            "filters": None,
            "sources": [],
        }
    title = draft.title or f"{draft.make} {draft.model} {draft.year}"
    draft.title = title
    return {
        "intent": "sell_listing",
        "listing_draft": draft,
        "missing_fields": [],
        "assistant_message": raw.get("assistant_message") or msg(lang, "sell_ready"),
        "filters": None,
        "sources": [],
    }


def emit_buy(state: CopilotState) -> dict[str, Any]:
    lang = state.get("lang") or "pl"
    raw = state.get("raw") or {}
    filters_raw = raw.get("filters") or {}
    filters = SearchFilters.model_validate(filters_raw)
    return {
        "intent": "buy_search",
        "filters": filters,
        "listing_draft": None,
        "missing_fields": [],
        "assistant_message": raw.get("assistant_message") or msg(lang, "buy_applied"),
        "sources": [],
    }


def emit_other(state: CopilotState) -> dict[str, Any]:
    lang = state.get("lang") or "pl"
    raw = state.get("raw") or {}
    return {
        "intent": "other",
        "assistant_message": raw.get("assistant_message") or msg(lang, "other"),
        "listing_draft": None,
        "filters": None,
        "missing_fields": [],
        "sources": [],
    }
