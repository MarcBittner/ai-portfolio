"""Invented past work of a heating and cooling company. Each case pairs the raw text with what staff did."""

LEADS = [
    ("No heat since last night, we have a newborn at home.", "book_today"),
    ("Furnace is blowing cold air and it's 20 degrees out.", "book_today"),
    ("AC quit. My mother is 88 and on oxygen.", "book_today"),
    ("Smell gas near the water heater in the basement.", "book_today"),
    ("Unit is leaking water through the kitchen ceiling.", "book_today"),
    ("Walk-in cooler at our deli is up to 50 degrees.", "book_today"),
    ("Upstairs is a sauna, thermostat says 89, two toddlers.", "book_today"),
    ("Outside unit is making a grinding noise and now it won't start.", "book_today"),
    ("Pipes might freeze, the boiler keeps shutting off.", "book_today"),
    ("Looking for a price to replace a 20 year old furnace.", "quote_visit"),
    ("Can you quote a heat pump for our addition?", "quote_visit"),
    ("We want to add central air this spring. What would it cost?", "quote_visit"),
    ("Need an estimate for ductwork in a finished attic.", "quote_visit"),
    ("Interested in a mini split for the garage, roughly how much?", "quote_visit"),
    ("Our AC is not broken but it is old. Thinking about a new one next year.", "nurture"),
    ("Do you offer a maintenance plan?", "nurture"),
    ("When should we schedule the fall tune-up?", "nurture"),
    ("Just checking whether you service our brand, no rush.", "nurture"),
    ("Can someone clean our gutters?", "not_ours"),
    ("I need an electrician for a panel upgrade.", "not_ours"),
    ("Is your company hiring installers?", "not_ours"),
    ("We sell discounted leads to HVAC companies, can we talk?", "not_ours"),
    ("Thermostat screen is blank, house is fine for now but it's getting colder.", "book_today"),
    ("Same problem as last time.", "book_today"),
    ("How much to get someone out today? The AC died and grandma is overheating.", "book_today"),
    ("What would it cost to have someone here tonight? House is at 52 degrees.", "book_today"),
]

QUOTES = [
    ("Replaced run capacitor on condenser. System cooling.", ["capacitor"]),
    ("Swapped dual run cap and contactor, contacts were pitted.", ["capacitor", "contactor"]),
    ("Cap was weak, changed it. Recommend new contactor next visit.", ["capacitor"]),
    ("Added 2 lb refrigerant, found no leak today.", ["refrigerant"]),
    ("Topped off 410A.", ["refrigerant"]),
    ("Replaced blower motor. Did not replace capacitor, tested good.", ["blower_motor"]),
    ("New ignitor installed, furnace fires.", ["ignitor"]),
    ("HSI cracked, put in a new one. Cleaned flame sensor.", ["ignitor", "flame_sensor"]),
    ("Pulled and cleaned flame sensor. No parts.", ["flame_sensor"]),
    ("Cleared condensate line, replaced pump.", ["drain_clear", "condensate_pump"]),
    ("Drain plugged, blew it out with nitrogen.", ["drain_clear"]),
    ("Customer declined blower motor. Replaced filter only.", ["filter"]),
    ("Changed TXV, weighed in charge.", ["expansion_valve", "refrigerant"]),
    ("Quoted a new condensate pump, not installed. Cleared drain.", ["drain_clear"]),
    ("Installed hard start kit on compressor.", ["hard_start"]),
    ("Filter and tune-up. Capacitor reading fine.", ["filter"]),
    ("Contactor replaced. Ants in it.", ["contactor"]),
    ("Did the usual on the Hendersons' unit.", ["filter", "drain_clear"]),
    ("Gassed it up, 3 pounds.", ["refrigerant"]),
    ("Blower wheel cleaned, motor OK. New filter.", ["filter"]),
]

CREDITS = [
    ("Credit memo 4411: returned compressor, core value", "warranty_recovery"),
    ("CM 90-2: rebate Q3 volume", "vendor_rebate"),
    ("Return of unused line set", "inventory_return"),
    ("Adj per phone call w/ Dale", "vendor_rebate"),
    ("Core credit TXV", "warranty_recovery"),
    ("Restock, 2 thermostats, less 15%", "inventory_return"),
    ("Price correction inv 8812", "price_correction"),
    ("Damaged in transit, coil", "inventory_return"),
    ("Annual loyalty", "vendor_rebate"),
    ("See attached", "price_correction"),
]

# Six weeks of rollout: (team, drafts offered, sent unchanged, edited, rejected) per week.
ROLLOUT = {
    "leads": {
        "Front office": [(70, 41, 20, 9), (74, 52, 17, 5), (69, 55, 11, 3), (72, 60, 10, 2), (75, 64, 9, 2),
                         (73, 64, 8, 1)],
        "After-hours answering": [(22, 9, 6, 7), (25, 8, 7, 10), (20, 5, 5, 10), (24, 5, 4, 15), (21, 3, 4, 14),
                                  (23, 3, 3, 17)],
    },
    "quotes": {
        "North crew": [(48, 22, 17, 9), (52, 31, 15, 6), (50, 34, 12, 4), (55, 40, 12, 3), (51, 40, 9, 2),
                       (54, 44, 8, 2)],
        "South crew": [(40, 12, 16, 12), (38, 15, 15, 8), (43, 22, 15, 6), (41, 26, 11, 4), (44, 30, 11, 3),
                       (42, 31, 9, 2)],
    },
}
