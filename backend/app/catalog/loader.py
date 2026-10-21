from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.catalog import constants as C


@lru_cache(maxsize=1)
def load_vehicle_catalog() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[1] / "data" / "vehicle_catalog.json"
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def list_makes() -> list[str]:
    return sorted((m["name"] for m in load_vehicle_catalog()["makes"]), key=str.casefold)


def list_models(make: str) -> list[str]:
    make_l = make.casefold()
    for m in load_vehicle_catalog()["makes"]:
        if m["name"].casefold() == make_l:
            return sorted((model["name"] for model in m["models"]), key=str.casefold)
    return []


def list_generations(make: str, model: str) -> list[str]:
    make_l = make.casefold()
    model_l = model.casefold()
    for m in load_vehicle_catalog()["makes"]:
        if m["name"].casefold() != make_l:
            continue
        for mod in m["models"]:
            if mod["name"].casefold() == model_l:
                return list(mod.get("generations") or [])
    return []


def catalog_options() -> dict[str, Any]:
    return {
        "fuels": C.labeled(C.FUELS, C.FUEL_LABELS),
        "transmissions": C.labeled(C.TRANSMISSIONS, C.TRANSMISSION_LABELS),
        "drivetrains": C.labeled(C.DRIVETRAINS, C.DRIVETRAIN_LABELS),
        "body_types": C.labeled(C.BODY_TYPES, C.BODY_TYPE_LABELS),
        "vehicle_conditions": C.labeled(C.VEHICLE_CONDITIONS, C.VEHICLE_CONDITION_LABELS),
        "damage_statuses": C.labeled(C.DAMAGE_STATUSES, C.DAMAGE_STATUS_LABELS),
        "steerings": C.labeled(C.STEERINGS, C.STEERING_LABELS),
        "seller_types": C.labeled(C.SELLER_TYPES, C.SELLER_TYPE_LABELS),
        "offer_types": C.labeled(C.OFFER_TYPES, C.OFFER_TYPE_LABELS),
        "countries": C.COUNTRIES,
        "voivodeships": C.VOIVODESHIPS,
        "colors": C.labeled(C.COLORS, C.COLOR_LABELS),
        "equipment": C.labeled(C.EQUIPMENT_OPTIONS, C.EQUIPMENT_LABELS),
        "equipment_categories": C.equipment_categories_payload(),
    }
