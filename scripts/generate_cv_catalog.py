"""Generate CV-scale vehicle_catalog.json (top PL makes / popular models)."""

from __future__ import annotations

import json
from pathlib import Path

# Seed listings depend on these exact make/model/generation triples — keep them.
CATALOG: list[dict] = [
    {
        "name": "Seat",
        "models": [
            {"name": "Altea", "generations": ["I (2004-2015)"]},
            {"name": "Leon", "generations": ["II (2005-2012)", "III (2012-2020)", "IV (2020-)"]},
            {"name": "Ibiza", "generations": ["IV (2008-2017)", "V (2017-)"]},
            {"name": "Arona", "generations": ["I (2017-)"]},
            {"name": "Ateca", "generations": ["I (2016-)"]},
            {"name": "Tarraco", "generations": ["I (2018-)"]},
        ],
    },
    {
        "name": "Cupra",
        "models": [
            {"name": "Formentor", "generations": ["I (2020-)"]},
            {"name": "Leon", "generations": ["I (2020-)"]},
            {"name": "Ateca", "generations": ["I (2018-)"]},
            {"name": "Born", "generations": ["I (2021-)"]},
        ],
    },
    {
        "name": "Toyota",
        "models": [
            {
                "name": "Corolla",
                "generations": ["E120 (2001-2007)", "E150 (2006-2013)", "E180 (2012-2019)", "E210 (2018-)"],
            },
            {"name": "Yaris", "generations": ["XP90 (2005-2011)", "XP130 (2011-2020)", "XP210 (2020-)"]},
            {"name": "RAV4", "generations": ["XA30 (2005-2012)", "XA40 (2012-2018)", "XA50 (2018-)"]},
            {"name": "Auris", "generations": ["E150 (2006-2012)", "E180 (2012-2018)"]},
            {"name": "C-HR", "generations": ["I (2016-)", "II (2023-)"]},
            {"name": "Camry", "generations": ["XV50 (2011-2017)", "XV70 (2017-)"]},
            {"name": "Aygo", "generations": ["AB10 (2005-2014)", "AB40 (2014-2021)"]},
            {"name": "Aygo X", "generations": ["I (2022-)"]},
            {"name": "Land Cruiser", "generations": ["J150 (2009-2024)", "J250 (2024-)"]},
            {"name": "Hilux", "generations": ["AN120 (2015-)"]},
            {"name": "Proace", "generations": ["II (2016-)"]},
            {"name": "Yaris Cross", "generations": ["I (2020-)"]},
        ],
    },
    {
        "name": "BMW",
        "models": [
            {"name": "320d", "generations": ["F30 (2011-2019)", "G20 (2018-)"]},
            {"name": "520d", "generations": ["F10 (2010-2017)", "G30 (2016-2023)", "G60 (2023-)"]},
            {"name": "X1", "generations": ["E84 (2009-2015)", "F48 (2015-2022)", "U11 (2022-)"]},
            {"name": "Seria 1", "generations": ["F20 (2011-2019)", "F40 (2019-)"]},
            {"name": "Seria 3", "generations": ["E90 (2005-2013)", "F30 (2011-2019)", "G20 (2018-)"]},
            {"name": "Seria 5", "generations": ["F10 (2010-2017)", "G30 (2016-2023)", "G60 (2023-)"]},
            {"name": "X3", "generations": ["F25 (2010-2017)", "G01 (2017-)"]},
            {"name": "X5", "generations": ["E70 (2006-2013)", "F15 (2013-2018)", "G05 (2018-)"]},
            {"name": "X4", "generations": ["F26 (2014-2018)", "G02 (2018-)"]},
            {"name": "iX", "generations": ["I20 (2021-)"]},
            {"name": "i4", "generations": ["G26 (2021-)"]},
        ],
    },
    {
        "name": "Volkswagen",
        "models": [
            {"name": "Golf", "generations": ["VI (2008-2013)", "VII (2012-2020)", "VIII (2019-)"]},
            {"name": "Passat", "generations": ["B7 (2010-2014)", "B8 (2014-2023)", "B9 (2023-)"]},
            {"name": "Tiguan", "generations": ["I (2007-2016)", "II (2016-)"]},
            {"name": "Polo", "generations": ["V (2009-2017)", "VI (2017-)"]},
            {"name": "T-Roc", "generations": ["I (2017-)"]},
            {"name": "T-Cross", "generations": ["I (2018-)"]},
            {"name": "Touran", "generations": ["I (2003-2015)", "II (2015-)"]},
            {"name": "Caddy", "generations": ["III (2004-2015)", "IV (2015-2020)", "V (2020-)"]},
            {"name": "Transporter", "generations": ["T5 (2003-2015)", "T6 (2015-2019)", "T6.1 (2019-)"]},
            {"name": "ID.3", "generations": ["I (2020-)"]},
            {"name": "ID.4", "generations": ["I (2020-)"]},
            {"name": "Arteon", "generations": ["I (2017-)"]},
            {"name": "Up!", "generations": ["I (2011-)"]},
        ],
    },
    {
        "name": "Audi",
        "models": [
            {"name": "A3", "generations": ["8P (2003-2013)", "8V (2012-2020)", "8Y (2020-)"]},
            {"name": "A4", "generations": ["B8 (2007-2015)", "B9 (2015-2023)", "B10 (2023-)"]},
            {"name": "A6", "generations": ["C7 (2011-2018)", "C8 (2018-)"]},
            {"name": "Q3", "generations": ["8U (2011-2018)", "F3 (2018-)"]},
            {"name": "Q5", "generations": ["8R (2008-2017)", "FY (2016-)"]},
            {"name": "Q7", "generations": ["4L (2005-2015)", "4M (2015-)"]},
            {"name": "Q2", "generations": ["GA (2016-)"]},
            {"name": "A1", "generations": ["8X (2010-2018)", "GB (2018-)"]},
            {"name": "A5", "generations": ["8T (2007-2016)", "F5 (2016-)"]},
            {"name": "e-tron", "generations": ["GE (2018-)"]},
            {"name": "Q8", "generations": ["4M (2018-)"]},
        ],
    },
    {
        "name": "Skoda",
        "models": [
            {"name": "Octavia", "generations": ["II (2004-2013)", "III (2012-2020)", "IV (2019-)"]},
            {"name": "Fabia", "generations": ["II (2007-2014)", "III (2014-2021)", "IV (2021-)"]},
            {"name": "Superb", "generations": ["II (2008-2015)", "III (2015-)"]},
            {"name": "Kodiaq", "generations": ["I (2016-)"]},
            {"name": "Karoq", "generations": ["I (2017-)"]},
            {"name": "Kamiq", "generations": ["I (2019-)"]},
            {"name": "Rapid", "generations": ["I (2012-2019)"]},
            {"name": "Scala", "generations": ["I (2019-)"]},
            {"name": "Enyaq", "generations": ["I (2020-)"]},
            {"name": "Roomster", "generations": ["I (2006-2015)"]},
            {"name": "Yeti", "generations": ["I (2009-2017)"]},
        ],
    },
    {
        "name": "Opel",
        "models": [
            {"name": "Astra", "generations": ["J (2009-2015)", "K (2015-2021)", "L (2021-)"]},
            {"name": "Corsa", "generations": ["D (2006-2014)", "E (2014-2019)", "F (2019-)"]},
            {"name": "Insignia", "generations": ["A (2008-2017)", "B (2017-)"]},
            {"name": "Mokka", "generations": ["I (2012-2019)", "II (2020-)"]},
            {"name": "Crossland", "generations": ["I (2017-)"]},
            {"name": "Grandland", "generations": ["I (2017-)"]},
            {"name": "Zafira", "generations": ["B (2005-2014)", "C (2011-2019)"]},
            {"name": "Combo", "generations": ["D (2011-2018)", "E (2018-)"]},
            {"name": "Vivaro", "generations": ["B (2014-2019)", "C (2019-)"]},
        ],
    },
    {
        "name": "Ford",
        "models": [
            {"name": "Focus", "generations": ["II (2004-2011)", "III (2010-2018)", "IV (2018-)"]},
            {"name": "Fiesta", "generations": ["VI (2008-2017)", "VII (2017-)"]},
            {"name": "Kuga", "generations": ["I (2008-2012)", "II (2012-2019)", "III (2019-)"]},
            {"name": "Mondeo", "generations": ["IV (2007-2014)", "V (2014-2022)"]},
            {"name": "Puma", "generations": ["II (2019-)"]},
            {"name": "EcoSport", "generations": ["II (2012-)"]},
            {"name": "Mustang", "generations": ["VI (2015-)"]},
            {"name": "Ranger", "generations": ["T6 (2011-2022)", "T7 (2022-)"]},
            {"name": "Transit", "generations": ["VII (2006-2013)", "VIII (2013-)"]},
            {"name": "Tourneo Custom", "generations": ["I (2012-)"]},
            {"name": "S-Max", "generations": ["I (2006-2014)", "II (2015-)"]},
            {"name": "Galaxy", "generations": ["II (2006-2015)", "III (2015-)"]},
        ],
    },
    {
        "name": "Mercedes-Benz",
        "models": [
            {"name": "C 220", "generations": ["W204 (2007-2014)", "W205 (2014-2021)", "W206 (2021-)"]},
            {"name": "E 220", "generations": ["W212 (2009-2016)", "W213 (2016-)"]},
            {"name": "GLC", "generations": ["X253 (2015-2022)", "X254 (2022-)"]},
            {"name": "A-Class", "generations": ["W176 (2012-2018)", "W177 (2018-)"]},
            {"name": "B-Class", "generations": ["W246 (2011-2018)", "W247 (2018-)"]},
            {"name": "CLA", "generations": ["C117 (2013-2019)", "C118 (2019-)"]},
            {"name": "GLA", "generations": ["X156 (2013-2019)", "H247 (2020-)"]},
            {"name": "GLE", "generations": ["W166 (2015-2018)", "V167 (2018-)"]},
            {"name": "Vito", "generations": ["W639 (2003-2014)", "W447 (2014-)"]},
            {"name": "Sprinter", "generations": ["W906 (2006-2018)", "W907 (2018-)"]},
            {"name": "EQC", "generations": ["N293 (2019-)"]},
        ],
    },
    {
        "name": "Hyundai",
        "models": [
            {"name": "i30", "generations": ["I (2007-2012)", "II (2011-2017)", "III (2016-)"]},
            {"name": "Tucson", "generations": ["II (2009-2015)", "III (2015-2020)", "NX4 (2020-)"]},
            {"name": "Kona", "generations": ["OS (2017-2023)", "SX2 (2023-)"]},
            {"name": "i20", "generations": ["I (2008-2014)", "II (2014-2020)", "III (2020-)"]},
            {"name": "i10", "generations": ["I (2007-2013)", "II (2013-2019)", "III (2019-)"]},
            {"name": "Santa Fe", "generations": ["III (2012-2018)", "IV (2018-)"]},
            {"name": "Ioniq", "generations": ["AE (2016-2022)"]},
            {"name": "Ioniq 5", "generations": ["NE (2021-)"]},
            {"name": "Bayon", "generations": ["I (2021-)"]},
            {"name": "Elantra", "generations": ["MD (2010-2015)", "AD (2015-2020)", "CN7 (2020-)"]},
        ],
    },
    {
        "name": "Kia",
        "models": [
            {"name": "Ceed", "generations": ["I (2006-2012)", "II (2012-2018)", "III (2018-)"]},
            {"name": "Sportage", "generations": ["III (2010-2015)", "IV (2015-2021)", "NQ5 (2021-)"]},
            {"name": "Rio", "generations": ["UB (2011-2017)", "YB (2017-)"]},
            {"name": "Stonic", "generations": ["I (2017-)"]},
            {"name": "Niro", "generations": ["DE (2016-2022)", "SG2 (2022-)"]},
            {"name": "Sorento", "generations": ["XM (2009-2014)", "UM (2014-2020)", "MQ4 (2020-)"]},
            {"name": "Picanto", "generations": ["TA (2011-2017)", "JA (2017-)"]},
            {"name": "XCeed", "generations": ["I (2019-)"]},
            {"name": "EV6", "generations": ["CV (2021-)"]},
            {"name": "Proceed", "generations": ["I (2018-)"]},
        ],
    },
    {
        "name": "Renault",
        "models": [
            {"name": "Clio", "generations": ["III (2005-2014)", "IV (2012-2019)", "V (2019-)"]},
            {"name": "Megane", "generations": ["III (2008-2016)", "IV (2015-)"]},
            {"name": "Captur", "generations": ["I (2013-2019)", "II (2019-)"]},
            {"name": "Scenic", "generations": ["III (2009-2016)", "IV (2016-)"]},
            {"name": "Kadjar", "generations": ["I (2015-)"]},
            {"name": "Austral", "generations": ["I (2022-)"]},
            {"name": "Arkana", "generations": ["I (2020-)"]},
            {"name": "Trafic", "generations": ["II (2001-2014)", "III (2014-)"]},
            {"name": "Master", "generations": ["III (2010-)"]},
            {"name": "Zoe", "generations": ["I (2012-)"]},
            {"name": "Talisman", "generations": ["I (2015-)"]},
        ],
    },
    {
        "name": "Peugeot",
        "models": [
            {"name": "208", "generations": ["I (2012-2019)", "II (2019-)"]},
            {"name": "308", "generations": ["I (2007-2013)", "II (2013-2021)", "III (2021-)"]},
            {"name": "3008", "generations": ["I (2008-2016)", "II (2016-)"]},
            {"name": "2008", "generations": ["I (2013-2019)", "II (2019-)"]},
            {"name": "5008", "generations": ["I (2009-2016)", "II (2017-)"]},
            {"name": "508", "generations": ["I (2010-2018)", "II (2018-)"]},
            {"name": "Partner", "generations": ["II (2008-2018)", "III (2018-)"]},
            {"name": "Boxer", "generations": ["III (2006-)"]},
            {"name": "Rifter", "generations": ["I (2018-)"]},
            {"name": "Traveller", "generations": ["I (2016-)"]},
        ],
    },
    {
        "name": "Citroen",
        "models": [
            {"name": "C3", "generations": ["II (2009-2016)", "III (2016-)"]},
            {"name": "C4", "generations": ["II (2010-2018)", "III (2020-)"]},
            {"name": "C5 Aircross", "generations": ["I (2018-)"]},
            {"name": "C3 Aircross", "generations": ["I (2017-)"]},
            {"name": "Berlingo", "generations": ["II (2008-2018)", "III (2018-)"]},
            {"name": "Jumpy", "generations": ["III (2016-)"]},
            {"name": "Jumper", "generations": ["III (2006-)"]},
            {"name": "C1", "generations": ["I (2005-2014)", "II (2014-2021)"]},
            {"name": "C4 Cactus", "generations": ["I (2014-)"]},
            {"name": "SpaceTourer", "generations": ["I (2016-)"]},
        ],
    },
    {
        "name": "Dacia",
        "models": [
            {"name": "Duster", "generations": ["I (2010-2017)", "II (2017-)"]},
            {"name": "Sandero", "generations": ["I (2008-2012)", "II (2012-2020)", "III (2020-)"]},
            {"name": "Logan", "generations": ["I (2004-2012)", "II (2012-2020)", "III (2020-)"]},
            {"name": "Jogger", "generations": ["I (2021-)"]},
            {"name": "Spring", "generations": ["I (2021-)"]},
            {"name": "Lodgy", "generations": ["I (2012-)"]},
            {"name": "Dokker", "generations": ["I (2012-)"]},
        ],
    },
    {
        "name": "Mazda",
        "models": [
            {"name": "3", "generations": ["BL (2008-2013)", "BM (2013-2019)", "BP (2019-)"]},
            {"name": "6", "generations": ["GH (2007-2012)", "GJ (2012-)"]},
            {"name": "CX-5", "generations": ["KE (2012-2017)", "KF (2017-)"]},
            {"name": "CX-3", "generations": ["DK (2015-)"]},
            {"name": "CX-30", "generations": ["DM (2019-)"]},
            {"name": "2", "generations": ["DE (2007-2014)", "DJ (2014-)"]},
            {"name": "MX-5", "generations": ["NC (2005-2015)", "ND (2015-)"]},
            {"name": "CX-60", "generations": ["KH (2022-)"]},
        ],
    },
    {
        "name": "Volvo",
        "models": [
            {"name": "XC60", "generations": ["I (2008-2017)", "II (2017-)"]},
            {"name": "V60", "generations": ["I (2010-2018)", "II (2018-)"]},
            {"name": "S60", "generations": ["II (2010-2018)", "III (2018-)"]},
            {"name": "XC90", "generations": ["I (2002-2014)", "II (2014-)"]},
            {"name": "XC40", "generations": ["I (2017-)"]},
            {"name": "V40", "generations": ["I (2012-2019)"]},
            {"name": "V90", "generations": ["II (2016-)"]},
            {"name": "S90", "generations": ["II (2016-)"]},
            {"name": "C40", "generations": ["I (2021-)"]},
        ],
    },
    {
        "name": "Honda",
        "models": [
            {"name": "Civic", "generations": ["VIII (2005-2011)", "IX (2011-2017)", "X (2015-2021)", "XI (2021-)"]},
            {"name": "CR-V", "generations": ["III (2006-2012)", "IV (2012-2018)", "V (2017-)"]},
            {"name": "Jazz", "generations": ["II (2008-2015)", "III (2015-2020)", "IV (2020-)"]},
            {"name": "HR-V", "generations": ["II (2015-2021)", "III (2021-)"]},
            {"name": "Accord", "generations": ["VIII (2008-2015)"]},
            {"name": "e", "generations": ["I (2019-)"]},
        ],
    },
    {
        "name": "Nissan",
        "models": [
            {"name": "Qashqai", "generations": ["I (2006-2013)", "II (2013-2021)", "III (2021-)"]},
            {"name": "Juke", "generations": ["I (2010-2019)", "II (2019-)"]},
            {"name": "X-Trail", "generations": ["T31 (2007-2013)", "T32 (2013-2021)", "T33 (2021-)"]},
            {"name": "Micra", "generations": ["K12 (2002-2010)", "K13 (2010-2016)", "K14 (2016-)"]},
            {"name": "Leaf", "generations": ["I (2010-2017)", "II (2017-)"]},
            {"name": "Navara", "generations": ["D40 (2005-2015)", "D23 (2014-)"]},
            {"name": "Note", "generations": ["E11 (2005-2013)", "E12 (2013-)"]},
            {"name": "Pulsar", "generations": ["C13 (2014-2018)"]},
        ],
    },
    {
        "name": "Fiat",
        "models": [
            {"name": "500", "generations": ["I (2007-)"]},
            {"name": "Panda", "generations": ["II (2003-2012)", "III (2011-)"]},
            {"name": "Tipo", "generations": ["II (2015-)"]},
            {"name": "500X", "generations": ["I (2014-)"]},
            {"name": "Doblo", "generations": ["II (2009-2022)", "III (2022-)"]},
            {"name": "Ducato", "generations": ["III (2006-)"]},
            {"name": "Punto", "generations": ["III (2005-2018)"]},
            {"name": "500L", "generations": ["I (2012-)"]},
        ],
    },
    {
        "name": "Suzuki",
        "models": [
            {"name": "Swift", "generations": ["III (2004-2010)", "IV (2010-2017)", "V (2017-)"]},
            {"name": "Vitara", "generations": ["IV (2015-)"]},
            {"name": "SX4 S-Cross", "generations": ["I (2013-)"]},
            {"name": "Jimny", "generations": ["III (1998-2018)", "IV (2018-)"]},
            {"name": "Ignis", "generations": ["II (2016-)"]},
            {"name": "Baleno", "generations": ["II (2015-)"]},
        ],
    },
    {
        "name": "Mitsubishi",
        "models": [
            {"name": "ASX", "generations": ["I (2010-2022)", "II (2023-)"]},
            {"name": "Outlander", "generations": ["II (2006-2012)", "III (2012-)"]},
            {"name": "Lancer", "generations": ["VIII (2007-2017)"]},
            {"name": "Space Star", "generations": ["II (2012-)"]},
            {"name": "Eclipse Cross", "generations": ["I (2017-)"]},
            {"name": "L200", "generations": ["IV (2005-2015)", "V (2015-)"]},
        ],
    },
    {
        "name": "Lexus",
        "models": [
            {"name": "NX", "generations": ["AZ10 (2014-2021)", "AZ20 (2021-)"]},
            {"name": "RX", "generations": ["AL10 (2008-2015)", "AL20 (2015-2022)", "AL30 (2022-)"]},
            {"name": "UX", "generations": ["ZA10 (2018-)"]},
            {"name": "IS", "generations": ["XE20 (2005-2013)", "XE30 (2013-)"]},
            {"name": "CT", "generations": ["ZWA10 (2010-2022)"]},
            {"name": "ES", "generations": ["XV60 (2012-2018)", "XZ10 (2018-)"]},
        ],
    },
    {
        "name": "Mini",
        "models": [
            {"name": "Cooper", "generations": ["R56 (2006-2013)", "F56 (2013-)"]},
            {"name": "Countryman", "generations": ["R60 (2010-2016)", "F60 (2016-)"]},
            {"name": "Clubman", "generations": ["R55 (2007-2014)", "F54 (2015-)"]},
            {"name": "Cabrio", "generations": ["R57 (2008-2015)", "F57 (2015-)"]},
            {"name": "Paceman", "generations": ["R61 (2012-2016)"]},
        ],
    },
    {
        "name": "Jeep",
        "models": [
            {"name": "Renegade", "generations": ["I (2014-)"]},
            {"name": "Compass", "generations": ["I (2006-2016)", "II (2016-)"]},
            {"name": "Wrangler", "generations": ["JK (2006-2018)", "JL (2017-)"]},
            {"name": "Grand Cherokee", "generations": ["WK2 (2010-2021)", "WL (2021-)"]},
            {"name": "Avenger", "generations": ["I (2023-)"]},
            {"name": "Cherokee", "generations": ["KL (2013-)"]},
        ],
    },
    {
        "name": "Land Rover",
        "models": [
            {"name": "Discovery Sport", "generations": ["L550 (2014-)"]},
            {"name": "Range Rover Evoque", "generations": ["L538 (2011-2018)", "L551 (2018-)"]},
            {"name": "Range Rover Sport", "generations": ["L494 (2013-2022)", "L461 (2022-)"]},
            {"name": "Discovery", "generations": ["L319 (2004-2016)", "L462 (2016-)"]},
            {"name": "Defender", "generations": ["L663 (2019-)"]},
            {"name": "Range Rover Velar", "generations": ["L560 (2017-)"]},
        ],
    },
    {
        "name": "Porsche",
        "models": [
            {"name": "Cayenne", "generations": ["I (2002-2010)", "II (2010-2017)", "III (2017-)"]},
            {"name": "Macan", "generations": ["I (2014-)"]},
            {"name": "911", "generations": ["997 (2004-2012)", "991 (2011-2019)", "992 (2018-)"]},
            {"name": "Panamera", "generations": ["I (2009-2016)", "II (2016-)"]},
            {"name": "Taycan", "generations": ["I (2019-)"]},
            {"name": "Boxster", "generations": ["987 (2004-2012)", "981 (2012-2016)", "982 (2016-)"]},
        ],
    },
    {
        "name": "Alfa Romeo",
        "models": [
            {"name": "Giulia", "generations": ["I (2016-)"]},
            {"name": "Stelvio", "generations": ["I (2016-)"]},
            {"name": "Giulietta", "generations": ["I (2010-2020)"]},
            {"name": "MiTo", "generations": ["I (2008-2018)"]},
            {"name": "Tonale", "generations": ["I (2022-)"]},
        ],
    },
    {
        "name": "Tesla",
        "models": [
            {"name": "Model 3", "generations": ["I (2017-)"]},
            {"name": "Model Y", "generations": ["I (2020-)"]},
            {"name": "Model S", "generations": ["I (2012-2021)", "II (2021-)"]},
            {"name": "Model X", "generations": ["I (2015-2021)", "II (2021-)"]},
        ],
    },
    {
        "name": "DS",
        "models": [
            {"name": "DS 3", "generations": ["I (2009-2019)", "II (2018-)"]},
            {"name": "DS 4", "generations": ["I (2011-2018)", "II (2021-)"]},
            {"name": "DS 7", "generations": ["I (2017-)"]},
            {"name": "DS 5", "generations": ["I (2011-2018)"]},
        ],
    },
    {
        "name": "Jaguar",
        "models": [
            {"name": "XE", "generations": ["I (2014-)"]},
            {"name": "XF", "generations": ["I (2007-2015)", "II (2015-)"]},
            {"name": "F-Pace", "generations": ["I (2015-)"]},
            {"name": "E-Pace", "generations": ["I (2017-)"]},
            {"name": "I-Pace", "generations": ["I (2018-)"]},
            {"name": "F-Type", "generations": ["I (2013-)"]},
        ],
    },
    {
        "name": "Subaru",
        "models": [
            {"name": "Forester", "generations": ["SH (2007-2012)", "SJ (2012-2018)", "SK (2018-)"]},
            {"name": "Outback", "generations": ["BR (2009-2014)", "BS (2014-2019)", "BT (2019-)"]},
            {"name": "XV", "generations": ["I (2011-2017)", "II (2017-)"]},
            {"name": "Impreza", "generations": ["GH (2007-2011)", "GJ (2011-2016)", "GK (2016-)"]},
            {"name": "Legacy", "generations": ["BM (2009-2014)", "BN (2014-)"]},
        ],
    },
    {
        "name": "Chevrolet",
        "models": [
            {"name": "Cruze", "generations": ["I (2008-2016)"]},
            {"name": "Aveo", "generations": ["T250 (2005-2011)", "T300 (2011-)"]},
            {"name": "Captiva", "generations": ["I (2006-2018)"]},
            {"name": "Orlando", "generations": ["I (2010-2018)"]},
            {"name": "Spark", "generations": ["M300 (2009-2015)", "M400 (2015-)"]},
        ],
    },
    {
        "name": "SsangYong",
        "models": [
            {"name": "Tivoli", "generations": ["I (2015-)"]},
            {"name": "Korando", "generations": ["C300 (2019-)"]},
            {"name": "Rexton", "generations": ["Y400 (2017-)"]},
            {"name": "XLV", "generations": ["I (2016-)"]},
        ],
    },
    {
        "name": "Iveco",
        "models": [
            {"name": "Daily", "generations": ["IV (2006-2014)", "VI (2014-)"]},
        ],
    },
]


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    out = root / "backend" / "app" / "data" / "vehicle_catalog.json"
    payload = {"makes": CATALOG}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    makes = len(CATALOG)
    models = sum(len(m["models"]) for m in CATALOG)
    gens = sum(len(mod["generations"]) for m in CATALOG for mod in m["models"])
    print(f"wrote {out}")
    print(f"makes={makes} models={models} generations={gens}")


if __name__ == "__main__":
    main()
