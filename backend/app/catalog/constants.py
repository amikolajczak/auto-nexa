"""Labels and option lists for listings, filters, and catalog options.

Value sets come from app.domain.enums; this module only adds display labels.
"""

from __future__ import annotations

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
    values,
)

FUELS = values(Fuel)
FUEL_LABELS = {
    "petrol": "Benzyna",
    "diesel": "Diesel",
    "hybrid": "Hybryda",
    "electric": "Elektryczny",
    "lpg": "LPG",
    "cng": "CNG",
}

TRANSMISSIONS = values(Transmission)
TRANSMISSION_LABELS = {"manual": "Manualna", "automatic": "Automatyczna"}

DRIVETRAINS = values(Drivetrain)
DRIVETRAIN_LABELS = {"fwd": "Na przód", "rwd": "Na tył", "awd": "4x4"}

BODY_TYPES = values(BodyType)
BODY_TYPE_LABELS = {
    "sedan": "Sedan",
    "hatchback": "Hatchback",
    "kombi": "Kombi",
    "suv": "SUV",
    "van": "Van",
    "coupe": "Coupe",
    "cabriolet": "Kabriolet",
    "pickup": "Pickup",
    "minivan": "Minivan",
}

VEHICLE_CONDITIONS = values(VehicleCondition)
VEHICLE_CONDITION_LABELS = {"new": "Nowy", "used": "Używany"}

DAMAGE_STATUSES = values(DamageStatus)
DAMAGE_STATUS_LABELS = {"undamaged": "Nieuszkodzony", "damaged": "Uszkodzony"}

STEERINGS = values(Steering)
STEERING_LABELS = {"lhd": "Po lewej", "rhd": "Po prawej"}

SELLER_TYPES = values(SellerType)
SELLER_TYPE_LABELS = {"private": "Osoba prywatna", "company": "Firma"}

OFFER_TYPES = values(OfferType)
OFFER_TYPE_LABELS = {"sale": "Sprzedaż", "leasing": "Leasing"}

COUNTRIES = [
    "Polska",
    "Niemcy",
    "Francja",
    "Włochy",
    "Holandia",
    "Belgia",
    "Czechy",
    "Słowacja",
    "Austria",
    "Szwecja",
    "USA",
    "Inny",
]

VOIVODESHIPS = [
    "dolnośląskie",
    "kujawsko-pomorskie",
    "lubelskie",
    "lubuskie",
    "łódzkie",
    "małopolskie",
    "mazowieckie",
    "opolskie",
    "podkarpackie",
    "podlaskie",
    "pomorskie",
    "śląskie",
    "świętokrzyskie",
    "warmińsko-mazurskie",
    "wielkopolskie",
    "zachodniopomorskie",
]

COLORS = [
    "biały",
    "czarny",
    "szary",
    "srebrny",
    "niebieski",
    "czerwony",
    "zielony",
    "żółty",
    "pomarańczowy",
    "brązowy",
    "beżowy",
    "złoty",
    "bordowy",
    "fioletowy",
    "inny",
]
COLOR_LABELS = {c: c.capitalize() for c in COLORS}

# Categorized equipment (otomoto-style). Each option is stored as a string value on listings.
# Labels here are Polish (API default); EN overrides live in frontend i18n catalog.equip*.
EQUIPMENT_CATEGORIES: list[dict] = [
    {
        "id": "climate",
        "label": "Klimatyzacja",
        "exclusive": True,
        "options": [
            ("ac_manual", "Manualna"),
            ("ac_automatic", "Automatyczna"),
            ("ac_dual_zone", "Automatyczna dwustrefowa"),
            ("ac_tri_zone", "Automatyczna trzystrefowa"),
            ("ac_quad_zone", "Automatyczna czterostrefowa"),
            ("ac_rear", "Klimatyzacja tylna"),
        ],
    },
    {
        "id": "seats",
        "label": "Fotele",
        "exclusive": False,
        "options": [
            ("seats_fabric", "Welurowe"),
            ("seats_leather", "Skórzane"),
            ("seats_partial_leather", "Częściowo skórzane"),
            ("seats_alcantara", "Alcantara"),
            ("seats_ventilated", "Wentylowane"),
            ("seats_heated", "Podgrzewane"),
            ("seats_heated_rear", "Podgrzewane tylne"),
            ("seats_electric", "Elektryczne"),
            ("seats_memory", "Z pamięcią"),
            ("seats_massage", "Z masażem"),
            ("seats_sport", "Sportowe"),
            ("seats_lumbar", "Regulacja odcinka lędźwiowego"),
            ("armrest_front", "Podłokietnik przedni"),
            ("armrest_rear", "Podłokietnik tylny"),
        ],
    },
    {
        "id": "safety",
        "label": "Bezpieczeństwo",
        "exclusive": False,
        "options": [
            ("abs", "ABS"),
            ("esp", "ESP"),
            ("asr", "ASR / kontrola trakcji"),
            ("airbags", "Poduszki powietrzne"),
            ("airbags_side", "Poduszki boczne"),
            ("airbags_curtain", "Poduszki kurtynowe"),
            ("airbags_knee", "Poduszka kolanowa"),
            ("lane_assist", "Asystent pasa ruchu"),
            ("lane_keep", "Aktywne utrzymanie pasa"),
            ("blind_spot", "Monitoring martwego pola"),
            ("collision_warning", "Ostrzeżenie przed kolizją"),
            ("emergency_brake", "Automatyczne hamowanie awaryjne"),
            ("traffic_sign", "Rozpoznawanie znaków"),
            ("driver_alert", "Asystent zmęczenia"),
            ("isofix", "Isofix"),
            ("tpms", "Czujniki ciśnienia opon"),
            ("alarm", "Alarm"),
            ("immobilizer", "Immobilizer"),
        ],
    },
    {
        "id": "multimedia",
        "label": "Multimedia",
        "exclusive": False,
        "options": [
            ("navigation", "Nawigacja"),
            ("bluetooth", "Bluetooth"),
            ("android_auto", "Android Auto"),
            ("apple_carplay", "Apple CarPlay"),
            ("wireless_carplay", "Bezprzewodowy CarPlay / Android Auto"),
            ("sound_system", "System audio premium"),
            ("head_up", "Wyświetlacz HUD"),
            ("digital_cockpit", "Cyfrowe zegary"),
            ("touchscreen", "Ekran dotykowy"),
            ("usb", "USB"),
            ("aux", "Wejście AUX"),
            ("cd_player", "Odtwarzacz CD"),
            ("dab_radio", "Radio DAB"),
            ("voice_control", "Sterowanie głosowe"),
            ("wifi_hotspot", "Hotspot Wi-Fi"),
            ("wireless_charger", "Indukcyjna ładowarka"),
        ],
    },
    {
        "id": "comfort",
        "label": "Komfort",
        "exclusive": False,
        "options": [
            ("cruise", "Tempomat"),
            ("cruise_adaptive", "Tempomat adaptacyjny"),
            ("keyless", "Keyless"),
            ("keyless_entry", "Keyless entry"),
            ("start_stop", "System Start-Stop"),
            ("heated_steering", "Podgrzewana kierownica"),
            ("multifunction_steering", "Kierownica wielofunkcyjna"),
            ("leather_steering", "Kierownica skórzana"),
            ("paddle_shifters", "Łopatki przy kierownicy"),
            ("power_windows_front", "Elektryczne szyby przód"),
            ("power_windows_rear", "Elektryczne szyby tył"),
            ("power_mirrors", "Elektryczne lusterka"),
            ("heated_mirrors", "Podgrzewane lusterka"),
            ("folding_mirrors", "Składane lusterka"),
            ("tint_windows", "Przyciemniane szyby"),
            ("sunroof", "Szyberdach"),
            ("panoramic_roof", "Dach panoramiczny"),
            ("power_tailgate", "Elektryczna klapa"),
            ("hands_free_tailgate", "Klapa hands-free"),
            ("rain_sensor", "Czujnik deszczu"),
            ("light_sensor", "Czujnik zmierzchu"),
            ("auto_dimming_mirror", "Lusterko elektrochromatyczne"),
            ("electric_handbrake", "Hamulec elektryczny"),
            ("drive_modes", "Tryby jazdy"),
        ],
    },
    {
        "id": "parking",
        "label": "Parkowanie",
        "exclusive": False,
        "options": [
            ("parking_sensors_front", "Czujniki przód"),
            ("parking_sensors_rear", "Czujniki tył"),
            ("camera_rear", "Kamera cofania"),
            ("camera_360", "Kamera 360°"),
            ("parking_assist", "Asystent parkowania"),
            ("remote_park", "Parkowanie zdalne"),
            ("cross_traffic", "Ostrzeżenie o ruchu poprzecznym"),
        ],
    },
    {
        "id": "lights",
        "label": "Oświetlenie",
        "exclusive": False,
        "options": [
            ("lights_halogen", "Halogenowe"),
            ("lights_led", "LED"),
            ("lights_xenon", "Xenon"),
            ("lights_matrix", "Matrix LED"),
            ("lights_laser", "Laserowe"),
            ("lights_adaptive", "Adaptacyjne"),
            ("lights_fog", "Przeciwmgielne"),
            ("lights_drl", "Światła do jazdy dziennej"),
            ("lights_auto_highbeam", "Automatyczne światła drogowe"),
            ("ambient_lighting", "Oświetlenie ambient"),
        ],
    },
    {
        "id": "assisted",
        "label": "Asystenci jazdy",
        "exclusive": False,
        "options": [
            ("adaptive_lights_assist", "Asystent świateł drogowych"),
            ("highway_assist", "Asystent jazdy autostradowej"),
            ("traffic_jam_assist", "Asystent korków"),
            ("hill_hold", "Asystent ruszania pod górę"),
            ("hill_descent", "Asystent zjazdu"),
            ("trailer_assist", "Asystent holowania"),
            ("night_vision", "Night vision"),
        ],
    },
    {
        "id": "performance",
        "label": "Napęd i zawieszenie",
        "exclusive": False,
        "options": [
            ("awd_system", "Napęd 4x4"),
            ("diff_lock", "Blokada dyferencjału"),
            ("sport_suspension", "Zawieszenie sportowe"),
            ("air_suspension", "Zawieszenie pneumatyczne"),
            ("adaptive_suspension", "Zawieszenie adaptacyjne"),
            ("sport_exhaust", "Sportowy wydech"),
            ("tuned", "Chip / tuning"),
        ],
    },
    {
        "id": "interior",
        "label": "Wnętrze",
        "exclusive": False,
        "options": [
            ("leather_dashboard", "Deska rozdzielcza skórzana"),
            ("wood_trim", "Wykończenie drewniane"),
            ("alu_trim", "Wykończenie aluminiowe"),
            ("carbon_trim", "Wykończenie carbon"),
            ("heated_washer", "Podgrzewane dysze spryskiwaczy"),
            ("dual_glazing", "Szyby akustyczne"),
            ("cargo_net", "Siatka bagażowa"),
            ("cargo_cover", "Roleta bagażnika"),
            ("ski_hatch", "Przelotka narciarska"),
            ("fridge", "Lodówka"),
        ],
    },
    {
        "id": "exterior",
        "label": "Nadwozie",
        "exclusive": False,
        "options": [
            ("alloy_wheels", "Alufelgi"),
            ("steel_wheels", "Felgi stalowe"),
            ("runflat", "Opony RunFlat"),
            ("spare_wheel", "Koło zapasowe"),
            ("repair_kit", "Zestaw naprawczy"),
            ("tow_hitch", "Hak holowniczy"),
            ("tow_hitch_removable", "Hak demontowalny"),
            ("roof_rails", "Relingi dachowe"),
            ("roof_box_prep", "Przygotowanie pod box"),
            ("body_kit", "Body kit / spoilery"),
            ("metallic_paint", "Lakier metalizowany"),
            ("matte_paint", "Lakier matowy"),
            ("wrap", "Oklejenie"),
            ("mudflaps", "Chlapacze"),
        ],
    },
    {
        "id": "other",
        "label": "Inne",
        "exclusive": False,
        "options": [
            ("service_book", "Książka serwisowa"),
            ("second_key", "Drugi kluczyk"),
            ("winter_tires", "Opony zimowe"),
            ("summer_tires", "Opony letnie"),
            ("allseason_tires", "Opony wielosezonowe"),
            ("extra_wheels", "Dodatkowy komplet kół"),
            ("registered_pl", "Zarejestrowany w PL"),
            ("vat_invoice", "Faktura VAT"),
            ("financing_ready", "Możliwość finansowania"),
            ("warranty", "Gwarancja"),
        ],
    },
]

EQUIPMENT_OPTIONS: list[str] = [value for cat in EQUIPMENT_CATEGORIES for value, _label in cat["options"]]

EQUIPMENT_LABELS: dict[str, str] = {value: label for cat in EQUIPMENT_CATEGORIES for value, label in cat["options"]}

# Old flat keys → new catalog values (seed / existing listings).
EQUIPMENT_LEGACY_MAP: dict[str, str] = {
    "air_conditioning": "ac_manual",
    "climate_control": "ac_automatic",
    "cruise_control": "cruise",
    "leather": "seats_leather",
    "heated_seats": "seats_heated",
    "parking_sensors": "parking_sensors_rear",
    "rear_camera": "camera_rear",
    "led_lights": "lights_led",
}


def equipment_categories_payload() -> list[dict]:
    return [
        {
            "id": cat["id"],
            "label": cat["label"],
            "exclusive": bool(cat.get("exclusive")),
            "options": [{"value": v, "label": lbl} for v, lbl in cat["options"]],
        }
        for cat in EQUIPMENT_CATEGORIES
    ]


def normalize_equipment(values: list[str] | None) -> list[str]:
    if not values:
        return []
    seen: set[str] = set()
    out: list[str] = []
    for raw in values:
        mapped = EQUIPMENT_LEGACY_MAP.get(raw, raw)
        if mapped in EQUIPMENT_LABELS and mapped not in seen:
            seen.add(mapped)
            out.append(mapped)
        elif mapped not in seen:
            # keep unknown legacy strings so they still display
            seen.add(mapped)
            out.append(mapped)
    return out


def labeled(values: list[str], labels: dict[str, str]) -> list[dict[str, str]]:
    return [{"value": v, "label": labels.get(v, v)} for v in values]
