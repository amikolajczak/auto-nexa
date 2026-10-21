"""Rewrite catalog.equip* / catalog.equipCat* keys in frontend i18n from EQUIPMENT_CATEGORIES."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.catalog.constants import EQUIPMENT_CATEGORIES  # noqa: E402

EN_CAT = {
    "climate": "Air conditioning",
    "seats": "Seats",
    "safety": "Safety",
    "multimedia": "Multimedia",
    "comfort": "Comfort",
    "parking": "Parking",
    "lights": "Lighting",
    "assisted": "Driver assists",
    "performance": "Drivetrain & suspension",
    "interior": "Interior",
    "exterior": "Exterior",
    "other": "Other",
}

EN_OPT = {
    "ac_manual": "Manual",
    "ac_automatic": "Automatic",
    "ac_dual_zone": "Dual-zone automatic",
    "ac_tri_zone": "Tri-zone automatic",
    "ac_quad_zone": "Quad-zone automatic",
    "ac_rear": "Rear air conditioning",
    "seats_fabric": "Fabric",
    "seats_leather": "Leather",
    "seats_partial_leather": "Partial leather",
    "seats_alcantara": "Alcantara",
    "seats_ventilated": "Ventilated",
    "seats_heated": "Heated",
    "seats_heated_rear": "Heated rear seats",
    "seats_electric": "Electric",
    "seats_memory": "Memory",
    "seats_massage": "Massage",
    "seats_sport": "Sport seats",
    "seats_lumbar": "Lumbar support",
    "armrest_front": "Front armrest",
    "armrest_rear": "Rear armrest",
    "abs": "ABS",
    "esp": "ESP",
    "asr": "ASR / traction control",
    "airbags": "Airbags",
    "airbags_side": "Side airbags",
    "airbags_curtain": "Curtain airbags",
    "airbags_knee": "Knee airbag",
    "lane_assist": "Lane assist",
    "lane_keep": "Lane keep assist",
    "blind_spot": "Blind-spot monitoring",
    "collision_warning": "Collision warning",
    "emergency_brake": "Autonomous emergency braking",
    "traffic_sign": "Traffic sign recognition",
    "driver_alert": "Driver alertness monitor",
    "isofix": "Isofix",
    "tpms": "Tyre pressure monitoring",
    "alarm": "Alarm",
    "immobilizer": "Immobilizer",
    "navigation": "Navigation",
    "bluetooth": "Bluetooth",
    "android_auto": "Android Auto",
    "apple_carplay": "Apple CarPlay",
    "wireless_carplay": "Wireless CarPlay / Android Auto",
    "sound_system": "Premium sound system",
    "head_up": "Head-up display",
    "digital_cockpit": "Digital cockpit",
    "touchscreen": "Touchscreen",
    "usb": "USB",
    "aux": "AUX input",
    "cd_player": "CD player",
    "dab_radio": "DAB radio",
    "voice_control": "Voice control",
    "wifi_hotspot": "Wi-Fi hotspot",
    "wireless_charger": "Wireless charger",
    "cruise": "Cruise control",
    "cruise_adaptive": "Adaptive cruise control",
    "keyless": "Keyless",
    "keyless_entry": "Keyless entry",
    "start_stop": "Start-Stop",
    "heated_steering": "Heated steering wheel",
    "multifunction_steering": "Multifunction steering wheel",
    "leather_steering": "Leather steering wheel",
    "paddle_shifters": "Paddle shifters",
    "power_windows_front": "Power windows front",
    "power_windows_rear": "Power windows rear",
    "power_mirrors": "Power mirrors",
    "heated_mirrors": "Heated mirrors",
    "folding_mirrors": "Folding mirrors",
    "tint_windows": "Tinted windows",
    "sunroof": "Sunroof",
    "panoramic_roof": "Panoramic roof",
    "power_tailgate": "Power tailgate",
    "hands_free_tailgate": "Hands-free tailgate",
    "rain_sensor": "Rain sensor",
    "light_sensor": "Light sensor",
    "auto_dimming_mirror": "Auto-dimming mirror",
    "electric_handbrake": "Electric handbrake",
    "drive_modes": "Drive modes",
    "parking_sensors_front": "Front sensors",
    "parking_sensors_rear": "Rear sensors",
    "camera_rear": "Rear camera",
    "camera_360": "360° camera",
    "parking_assist": "Parking assist",
    "remote_park": "Remote parking",
    "cross_traffic": "Rear cross-traffic alert",
    "lights_halogen": "Halogen",
    "lights_led": "LED",
    "lights_xenon": "Xenon",
    "lights_matrix": "Matrix LED",
    "lights_laser": "Laser",
    "lights_adaptive": "Adaptive",
    "lights_fog": "Fog lights",
    "lights_drl": "Daytime running lights",
    "lights_auto_highbeam": "Auto high beam",
    "ambient_lighting": "Ambient lighting",
    "adaptive_lights_assist": "High-beam assist",
    "highway_assist": "Highway assist",
    "traffic_jam_assist": "Traffic jam assist",
    "hill_hold": "Hill-hold assist",
    "hill_descent": "Hill descent control",
    "trailer_assist": "Trailer assist",
    "night_vision": "Night vision",
    "awd_system": "All-wheel drive",
    "diff_lock": "Differential lock",
    "sport_suspension": "Sport suspension",
    "air_suspension": "Air suspension",
    "adaptive_suspension": "Adaptive suspension",
    "sport_exhaust": "Sport exhaust",
    "tuned": "Chiptuned",
    "leather_dashboard": "Leather dashboard",
    "wood_trim": "Wood trim",
    "alu_trim": "Aluminium trim",
    "carbon_trim": "Carbon trim",
    "heated_washer": "Heated washer jets",
    "dual_glazing": "Acoustic glazing",
    "cargo_net": "Cargo net",
    "cargo_cover": "Boot cover",
    "ski_hatch": "Ski hatch",
    "fridge": "Fridge",
    "alloy_wheels": "Alloy wheels",
    "steel_wheels": "Steel wheels",
    "runflat": "RunFlat tyres",
    "spare_wheel": "Spare wheel",
    "repair_kit": "Tyre repair kit",
    "tow_hitch": "Tow hitch",
    "tow_hitch_removable": "Removable tow hitch",
    "roof_rails": "Roof rails",
    "roof_box_prep": "Roof box prep",
    "body_kit": "Body kit / spoilers",
    "metallic_paint": "Metallic paint",
    "matte_paint": "Matte paint",
    "wrap": "Vinyl wrap",
    "mudflaps": "Mudflaps",
    "service_book": "Service book",
    "second_key": "Second key",
    "winter_tires": "Winter tyres",
    "summer_tires": "Summer tyres",
    "allseason_tires": "All-season tyres",
    "extra_wheels": "Extra wheel set",
    "registered_pl": "Registered in Poland",
    "vat_invoice": "VAT invoice",
    "financing_ready": "Financing available",
    "warranty": "Warranty",
}


def build_block(lang: str) -> str:
    lines: list[str] = []
    for cat in EQUIPMENT_CATEGORIES:
        cid = cat["id"]
        label = EN_CAT.get(cid, cat["label"]) if lang == "en" else cat["label"]
        lines.append(f'  "catalog.equipCat.{cid}": "{label}",')
    for cat in EQUIPMENT_CATEGORIES:
        for value, pl_label in cat["options"]:
            label = EN_OPT.get(value, pl_label) if lang == "en" else pl_label
            safe = label.replace('"', '\\"')
            lines.append(f'  "catalog.equip.{value}": "{safe}",')
    return "\n".join(lines)


def patch_file(path: Path, lang: str) -> None:
    text = path.read_text(encoding="utf-8")
    block = build_block(lang)
    pattern = re.compile(
        r'  "catalog\.equipCat\.[^"]+":[\s\S]*?"catalog\.equip\.[^"]+":[^\n]+,?\n(?:  "catalog\.equip\.[^"]+":[^\n]+,?\n)*',
        re.M,
    )
    # Simpler: from first equipCat to last equip. before next non-equip or end
    start = text.find('"catalog.equipCat.')
    if start < 0:
        raise SystemExit(f"no equipCat in {path}")
    # find start of line
    start = text.rfind("\n", 0, start) + 1
    # find last catalog.equip. line
    last = None
    for m in re.finditer(r'  "catalog\.equip\.[^"]+":[^\n]+\n', text):
        last = m
    if not last:
        raise SystemExit(f"no equip keys in {path}")
    end = last.end()
    new_text = text[:start] + block + "\n" + text[end:]
    path.write_text(new_text, encoding="utf-8")
    print(f"patched {path} ({lang})")


def main() -> None:
    patch_file(ROOT / "frontend" / "src" / "i18n" / "pl.ts", "pl")
    patch_file(ROOT / "frontend" / "src" / "i18n" / "en.ts", "en")
    n = sum(len(c["options"]) for c in EQUIPMENT_CATEGORIES)
    print(f"categories={len(EQUIPMENT_CATEGORIES)} options={n}")


if __name__ == "__main__":
    main()
