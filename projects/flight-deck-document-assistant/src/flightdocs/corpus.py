"""Synthetic documents for a fictional twin turboprop, the KT-70. Not real procedures. A section is a procedure, a table or plain text."""

DOCS = {
    "QRH": "KT-70 Quick Reference Handbook, Rev 14",
    "AFM": "KT-70 Flight Manual, Rev 9",
    "MEL": "KT-70 Minimum Equipment List, Rev 6",
    "OPS": "Operations Bulletin OB-31",
}

SECTIONS = [
    {"doc": "QRH", "sec": "1.1", "title": "Hydraulic system low pressure", "page": 12, "kind": "procedure", "lines": [
        "CAUTION: With hydraulic pressure lost, nosewheel steering is not available. Plan to stop on the runway and be towed.",
        "1. Hydraulic pump switch: OFF, wait 5 seconds, then ON.",
        "2. If pressure stays below 1800 psi: standby pump switch ON.",
        "3. Flaps: select landing setting early; extension on the standby pump takes up to 40 seconds.",
        "4. Landing gear: use the alternate gear extension (section 1.2).",
        "5. Add 15 knots to approach speed if flaps are not at the landing setting.",
        "6. Declare the need for a tow with air traffic control.",
    ]},
    {"doc": "QRH", "sec": "1.2", "title": "Alternate landing gear extension", "page": 14, "kind": "procedure", "lines": [
        "CAUTION: Once the gear is released by the alternate system it cannot be retracted in flight.",
        "1. Airspeed: below 160 knots.",
        "2. Landing gear lever: DOWN.",
        "3. Alternate release handle under the floor panel: pull fully until it locks.",
        "4. Wait up to 90 seconds for three green lights.",
        "5. If one light stays dark, yaw the aircraft gently to help the leg lock.",
    ]},
    {"doc": "QRH", "sec": "2.1", "title": "Engine fire in flight", "page": 22, "kind": "procedure", "lines": [
        "WARNING: Confirm the affected engine with both pilots before moving any lever. Shutting down the good engine is not recoverable at low height.",
        "1. Power lever, affected engine: IDLE.",
        "2. Condition lever, affected engine: FUEL OFF.",
        "3. Fire handle, affected engine: PULL.",
        "4. Fire extinguisher bottle 1: DISCHARGE.",
        "5. If the fire warning is still on after 30 seconds: DISCHARGE bottle 2.",
        "6. Land at the nearest suitable airport.",
    ]},
    {"doc": "QRH", "sec": "2.2", "title": "Engine oil pressure low", "page": 25, "kind": "procedure", "lines": [
        "1. Engine oil pressure gauge: cross-check with the affected engine's oil temperature.",
        "2. If pressure is below 40 psi: power lever to IDLE.",
        "3. If pressure stays below 40 psi for 60 seconds: shut down the engine with the engine shutdown checklist.",
        "4. Land at the nearest suitable airport.",
    ]},
    {"doc": "QRH", "sec": "3.1", "title": "Generator failure", "page": 31, "kind": "procedure", "lines": [
        "1. Generator switch, affected side: RESET, then ON. One reset attempt only.",
        "2. If the generator does not come back: switch OFF.",
        "3. Electrical load: keep below 300 amps; switch off the cabin recirculation fans and the galley.",
        "4. Do not dispatch again until maintenance has cleared the fault or the equipment list allows it.",
    ]},
    {"doc": "QRH", "sec": "4.1", "title": "Bleed air overheat", "page": 38, "kind": "procedure", "lines": [
        "1. Bleed switch, affected side: OFF.",
        "2. Air conditioning pack, affected side: OFF.",
        "3. Descend to 20000 feet or below.",
        "4. Leave icing conditions: wing de-ice on the affected side is not available.",
    ]},
    {"doc": "QRH", "sec": "5.1", "title": "Crew alert messages", "page": 5, "kind": "table",
     "caption": "KT-70 crew alert messages", "header": ["Alert", "Meaning", "Action"], "rows": [
         ["HYD-21", "Main hydraulic pressure low", "Follow the hydraulic system low pressure procedure (section 1.1)."],
         ["ENG-47", "Engine oil pressure low", "Follow the engine oil pressure low procedure (section 2.2)."],
         ["ELC-12", "Generator offline", "Follow the generator failure procedure (section 3.1)."],
         ["BLD-33", "Bleed air duct overheat", "Follow the bleed air overheat procedure (section 4.1)."],
     ]},
    {"doc": "AFM", "sec": "2.1", "title": "Airspeed limitations", "page": 18, "kind": "table",
     "caption": "KT-70 airspeed limits", "header": ["Limit", "Condition", "Speed"], "rows": [
         ["VMO", "maximum operating speed", "250 knots"],
         ["VLE", "maximum speed with landing gear extended", "180 knots"],
         ["VLO", "maximum speed to operate the landing gear", "160 knots"],
         ["VFE", "maximum speed with landing flaps", "145 knots"],
     ]},
    {"doc": "AFM", "sec": "2.2", "title": "Wind limitations", "page": 20, "kind": "table",
     "caption": "KT-70 wind limits for takeoff and landing", "header": ["Wind", "Runway", "Maximum"], "rows": [
         ["crosswind dry", "dry runway", "32 knots"],
         ["crosswind wet", "wet runway", "25 knots"],
         ["tailwind", "any runway", "10 knots"],
     ]},
    {"doc": "AFM", "sec": "3.1", "title": "Flight in icing conditions", "page": 27, "kind": "text", "lines": [
        "Icing conditions exist when the outside air temperature is 5 C or below and visible moisture is present.",
        "Engine inlet anti-ice must be ON before entering icing conditions. Flight in severe icing is prohibited.",
    ]},
    {"doc": "AFM", "sec": "3.2", "title": "Fuel limitations", "page": 29, "kind": "text", "lines": [
        "Approved fuel is Jet A or Jet A-1. The maximum fuel imbalance between the left and right tanks is 200 kg.",
        "Minimum fuel temperature before takeoff is minus 35 C.",
    ]},
    {"doc": "MEL", "sec": "7.1", "title": "Dispatch with inoperative equipment", "page": 44, "kind": "table",
     "caption": "KT-70 dispatch items", "header": ["Item", "Inoperative equipment", "Dispatch condition"], "rows": [
         ["M-24", "one generator", "May dispatch for 3 days if the auxiliary power unit generator works and the flight stays out of icing conditions."],
         ["M-30", "wing de-ice on one side", "May dispatch only if no icing conditions are forecast along the route."],
         ["M-34", "weather radar", "May dispatch in daytime if no thunderstorms are forecast within 20 nautical miles of the route."],
         ["M-36", "one air conditioning pack", "May dispatch with a maximum altitude of 20000 feet."],
     ]},
    {"doc": "OPS", "sec": "1", "title": "Cold weather walk-around", "page": 2, "kind": "procedure", "lines": [
        "WARNING: Do not take off with frost, ice or snow on the wings or tail. A thin layer is enough to raise stall speed.",
        "1. Check the wing leading edges and upper surfaces by touch, not only by sight.",
        "2. Check that the pitot probes and static ports are clear.",
        "3. Request de-icing if any contamination is found and note the holdover time.",
    ]},
    {"doc": "OPS", "sec": "2", "title": "Electronic flight bag battery rule", "page": 3, "kind": "text", "lines": [
        "Each pilot must start the duty day with the electronic flight bag charged to at least 80 percent and carry a charger.",
    ]},
]
