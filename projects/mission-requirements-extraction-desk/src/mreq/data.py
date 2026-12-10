"""Made-up mission documents and spacecraft buses."""

MISSIONS = [
    {
        "id": "wildfire",
        "title": "Wildfire thermal imager",
        "blurb": "Three documents that do not agree with each other.",
        "docs": [
            {"id": "agency-conops", "title": "Agency concept of operations", "text":
                "The mission detects new wildfires from a sun-synchronous orbit at 550 km.\n"
                "The thermal imager has a mass of 18 kg.\n"
                "The agency expects the spacecraft to operate for 3 years.\n"
                "Imagery volume is 40 GB per day."},
            {"id": "payload-icd", "title": "Payload interface sheet, rev C", "text":
                "Instrument mass including harness: 21.5 kg.\n"
                "Orbit average power draw is about 45 W.\n"
                "Peak power during calibration: 90 W.\n"
                "Pointing accuracy required: 0.1 deg."},
            {"id": "ops-email", "title": "Email from the ground team", "text":
                "We can live with the 550 km orbit.\n"
                "Plan on 40 GB per day coming down."},
        ],
    },
    {
        "id": "rf-survey",
        "title": "Maritime radio survey",
        "blurb": "Clean inputs: every field is stated once and agrees.",
        "docs": [
            {"id": "spec", "title": "Payload specification", "text":
                "Receiver mass: 7 kg.\n"
                "Orbit average power: 22 W.\n"
                "Pointing accuracy: 1.0 deg.\n"
                "Data volume: 6 GB per day."},
            {"id": "mission-note", "title": "Mission note", "text":
                "Target orbit altitude is 500 km.\n"
                "Design life: 2 years."},
        ],
    },
    {
        "id": "early-inquiry",
        "title": "Early agency inquiry",
        "blurb": "A first email with most of the numbers missing.",
        "docs": [
            {"id": "inquiry", "title": "Email from a program office", "text":
                "We are exploring a hyperspectral payload for crop monitoring.\n"
                "Payload mass is TBD, probably 25 to 35 kg.\n"
                "We would like an orbit near 600 km.\n"
                "What would it take to fly this?"},
        ],
    },
]

BUSES = [
    {"id": "small", "name": "Small bus (12U class)", "payload_mass_kg": 12, "payload_power_w": 40,
     "pointing_deg": 0.5, "data_gb_per_day": 15, "altitude_km": (400, 600), "design_life_years": 3},
    {"id": "medium", "name": "Medium bus (ESPA class)", "payload_mass_kg": 40, "payload_power_w": 120,
     "pointing_deg": 0.05, "data_gb_per_day": 80, "altitude_km": (400, 800), "design_life_years": 5},
    {"id": "large", "name": "Large bus (ESPA Grande class)", "payload_mass_kg": 150, "payload_power_w": 450,
     "pointing_deg": 0.02, "data_gb_per_day": 300, "altitude_km": (400, 1200), "design_life_years": 7},
]
