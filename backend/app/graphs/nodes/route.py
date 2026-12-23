"""Intent classification and the sell / buy / other branches (ADR 0009).

The model classifies and extracts typed facts; everything the user reads here is produced by
code from those facts.
"""

from typing import Any

from langchain_core.runnables import RunnableConfig

from app.catalog.loader import list_generations
from app.catalog.resolve import (
    catalog_hint_for_prompt,
    choices_for_field,
    format_choices,
    infer_generation_from_text,
    infer_make_model_from_text,
    normalize_draft_dict,
)
from app.domain.enums import Fuel, VehicleCondition
from app.graphs.i18n_msgs import field_label, msg
from app.graphs.state import CopilotState
from app.llm.contracts import CopilotModel, Intent
from app.schemas.copilot import ListingDraft
from app.schemas.listing import ListingFilters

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


def model_from(config: RunnableConfig) -> CopilotModel:
    return config["configurable"]["model"]


async def classify_intent(state: CopilotState, config: RunnableConfig) -> dict[str, Any]:
    intent = await model_from(config).classify(state["message"], state.get("history") or [], state.get("lang") or "pl")
    return {"intent": intent}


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


def next_sell_step(draft: ListingDraft, lang: str) -> dict[str, Any]:
    """Ask for the next missing field (with catalog choices when there are any), or confirm."""
    missing = compute_missing(draft)
    if missing:
        label = field_label(lang, missing[0])
        choices_text = format_choices(choices_for_field(missing[0], draft.model_dump(), lang=lang))
        message = (
            msg(lang, "sell_ask_choices", field=label, choices=choices_text)
            if choices_text
            else msg(lang, "sell_ask", field=label)
        )
    else:
        draft.title = draft.title or f"{draft.make} {draft.model} {draft.year}"
        message = msg(lang, "sell_ready")
    return {
        "intent": Intent.SELL,
        "listing_draft": draft,
        "missing_fields": missing,
        "assistant_message": message,
    }


async def sell(state: CopilotState, config: RunnableConfig) -> dict[str, Any]:
    lang = state.get("lang") or "pl"
    existing = state.get("draft") or ListingDraft()
    known = existing.model_dump(mode="json")
    facts = await model_from(config).extract_listing(
        state["message"], state.get("history") or [], known, catalog_hint_for_prompt(known), lang
    )
    incoming = facts.model_dump(mode="json", exclude_none=True)
    # Catalog fallback: a make or model the extraction missed but the text names verbatim.
    inferred = infer_make_model_from_text(state["message"], {**known, **incoming})
    for key, value in inferred.items():
        incoming.setdefault(key, value)
    # Same for a generation the text names by its code ("Golf VII") but the extraction left out.
    car = {**known, **incoming}
    if not car.get("generation") and car.get("make") and car.get("model"):
        generation = infer_generation_from_text(state["message"], str(car["make"]), str(car["model"]))
        if generation:
            incoming["generation"] = generation
    return next_sell_step(merge_draft(existing, incoming), lang)


async def buy(state: CopilotState, config: RunnableConfig) -> dict[str, Any]:
    lang = state.get("lang") or "pl"
    extracted = await model_from(config).extract_filters(
        state["message"], state.get("history") or [], catalog_hint_for_prompt({}), lang
    )
    stated = normalize_draft_dict(extracted.model_dump(mode="json", exclude_none=True))
    # A buy turn refines the search the user has, the way the sell flow fills in the draft: the
    # criteria stated now replace their old values, the rest stay (ADR 0014).
    current = state.get("search")
    base = current.model_dump(mode="json", exclude_none=True) if current else {}
    filters = ListingFilters.model_validate({**base, **stated})
    return {"intent": Intent.BUY, "filters": filters, "assistant_message": msg(lang, "buy_applied")}


def other(state: CopilotState) -> dict[str, Any]:
    return {"intent": Intent.OTHER, "assistant_message": msg(state.get("lang"), "other")}
