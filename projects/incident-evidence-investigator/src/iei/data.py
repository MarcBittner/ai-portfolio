"""Invented incidents, documents and links. Each record is tagged by hand with what it shows about a control."""

CONTROLS = {
    "switching-order": "Switching order matches the single-line diagram",
    "voltage-test": "Absence-of-voltage test before touching",
    "remote-racking": "Remote racking keeps the technician out of the arc boundary",
    "arc-ppe": "Arc-rated PPE worn for the task",
    "job-briefing": "Job briefing covers the changed condition",
    "sling-inspection": "Pre-use sling inspection",
    "exclusion-zone": "Exclusion zone under the suspended load",
    "lift-plan": "Lift plan states load weight and rigging",
    "alarm-response": "Coolant alarm answered within the response time",
    "coolant-check": "Coolant fittings inspected on schedule",
    "escalation": "Repeated alarms escalated to the site lead",
}

# level: engineering beats administrative beats training
LEVELS = {"engineering": 3, "administrative": 2, "training": 1}

FIXES = {
    "switching-order": ("Lock the order to the current diagram revision: the work system refuses to issue an order drawn from a superseded diagram", "engineering"),
    "voltage-test": ("Add a hold point in the switching order: the next step stays locked until the test result and tester are recorded", "administrative"),
    "remote-racking": ("Fit the remote racking device to this switchgear line and remove the manual racking handle from the room", "engineering"),
    "arc-ppe": ("Stage rated PPE at the switchgear door and check it at the job briefing", "administrative"),
    "job-briefing": ("Require a new briefing whenever the order, crew or equipment state changes", "administrative"),
    "sling-inspection": ("Colour-tag slings by inspection period and remove untagged slings from the yard", "administrative"),
    "exclusion-zone": ("Install physical barriers with a gate that the signaller controls", "engineering"),
    "lift-plan": ("Block the lift permit until load weight and rigging arrangement are filled in", "administrative"),
    "alarm-response": ("Make an unanswered coolant alarm derate the rack automatically", "engineering"),
    "coolant-check": ("Generate the inspection work order from the maintenance system and track it to closure", "administrative"),
    "escalation": ("Page the site lead automatically on the third alarm from one asset in a shift", "engineering"),
}

INCIDENTS = [
    {"id": "INC-214", "title": "Arc flash near miss while racking a 13.8 kV breaker", "site": "North substation", "date": "2026-10-06", "assets": ["swgr-b"],
     "report": "Technician was racking breaker 52-7 into the switchgear bus when an arc started at the stabs. Door was open. Minor burn to glove, no injury. The bus was expected to be dead.",
     "expect_docs": ["E-01", "E-02", "E-03", "E-04", "E-05", "E-06", "P-SW", "H-031"],
     "expect_threads": ["switching-order", "voltage-test", "remote-racking"]},
    {"id": "INC-221", "title": "Radiator panel dropped during a transformer lift", "site": "East yard", "date": "2026-10-19", "assets": ["crane-2"],
     "report": "A sling parted while the crane was lifting a transformer radiator panel. The panel fell two metres next to a rigger. No injury.",
     "expect_docs": ["L-01", "L-02", "L-03", "L-04", "P-LIFT", "H-044"],
     "expect_threads": ["sling-inspection", "exclusion-zone", "lift-plan"]},
    {"id": "INC-230", "title": "Battery rack overheated after a coolant leak", "site": "Desert storage site", "date": "2026-11-02", "assets": ["bess-4"],
     "report": "Rack 4 in the battery storage container reached high temperature overnight. Coolant was found under the rack. The system tripped and there was no fire.",
     "expect_docs": ["B-01", "B-02", "B-03", "B-04", "P-BESS", "H-052"],
     "expect_threads": ["alarm-response", "coolant-check", "escalation"]},
]

ASSETS = {"swgr-b": "13.8 kV switchgear B", "crane-2": "Mobile crane 2", "bess-4": "Battery rack 4"}


def _d(i, kind, title, text, case="", when="", obs=(), governs="", requires=()):
    return {"id": i, "kind": kind, "title": title, "text": text, "case": case, "when": when,
            "obs": list(obs), "governs": governs, "requires": list(requires)}


DOCS = [
    _d("E-01", "witness statement", "Technician's account", "I had the switching order on the tablet. It showed bus B dead with the tie open. I did not meter the bus because the order said step 6 was done. I started to rack breaker 52-7 by hand with the door open.", "INC-214", "09:42", [("voltage-test", "failed"), ("remote-racking", "failed")]),
    _d("E-02", "system log", "SCADA event log", "08:57 tie breaker 52-T reported CLOSED. Bus B remained energized through the tie. 09:41 protection trip on bus B.", "INC-214", "08:57", [("switching-order", "failed")]),
    _d("E-03", "work document", "Switching order SO-1188", "Order drawn from single-line diagram revision 7. Step 6 marked complete: bus B de-energized. No field for voltage test reading. Tie breaker 52-T not listed.", "INC-214", "07:30", [("switching-order", "failed"), ("voltage-test", "failed")]),
    _d("E-04", "engineering record", "Diagram revision history", "Single-line diagram revision 8, issued 3 weeks before the event, added tie breaker 52-T between bus A and bus B. The work system still served revision 7.", "INC-214", "", [("switching-order", "failed")]),
    _d("E-05", "work document", "Tool sign-out sheet", "Voltage detector kit 3 signed out at 06:50 and returned unused in its sealed pouch. Remote racking device not signed out; it was at the south substation.", "INC-214", "06:50", [("voltage-test", "failed"), ("remote-racking", "failed")]),
    _d("E-06", "witness statement", "Second crew member", "We briefed at 07:00. Nobody mentioned the new tie breaker. Manual racking is what we usually do on switchgear B. He was wearing the rated suit and hood.", "INC-214", "10:15", [("job-briefing", "failed"), ("remote-racking", "failed"), ("arc-ppe", "held")]),
    _d("E-07", "site note", "Weather and site conditions", "Clear, 18 C, dry floor in the switchgear room, lighting adequate.", "INC-214", "09:00"),
    _d("E-08", "site note", "Canteen and parking notice", "North lot closed for paving this week. Crew parked at the east gate.", "INC-214", "06:30"),

    _d("L-01", "witness statement", "Rigger's account", "I was standing under the panel to steady it with my hand. The yellow sling went with a bang. I never looked at the tag.", "INC-221", "14:12", [("exclusion-zone", "failed"), ("sling-inspection", "failed")]),
    _d("L-02", "site photo note", "Photo of the parted sling", "Sling shows cuts across one edge and older abrasion. Inspection tag illegible. No edge protector on the panel corner.", "INC-221", "14:40", [("sling-inspection", "failed")]),
    _d("L-03", "work document", "Lift permit LP-77", "Load weight field blank. Rigging arrangement: see crew. No barrier plan drawn.", "INC-221", "13:00", [("lift-plan", "failed"), ("exclusion-zone", "failed")]),
    _d("L-04", "witness statement", "Crane operator", "No weight was given to me. I estimated it from the last panel. There were no barriers, people walked through.", "INC-221", "14:30", [("lift-plan", "failed"), ("exclusion-zone", "failed")]),
    _d("L-05", "site note", "Weather", "Wind 9 km/h, within the lifting limit.", "INC-221", "14:00"),
    _d("L-06", "site note", "Delivery schedule", "Replacement fans arrive Thursday.", "INC-221", "08:00"),

    _d("B-01", "system log", "Battery management log", "22:10 coolant low-pressure alarm rack 4. 23:05 same alarm. 00:40 same alarm. All three acknowledged from the remote desk, no dispatch. 02:15 high temperature trip.", "INC-230", "22:10", [("alarm-response", "failed"), ("escalation", "failed")]),
    _d("B-02", "witness statement", "Night desk operator", "The pressure alarm has chattered before, so I acknowledged it. I did not call the site lead. The procedure does not say how many repeats mean a call.", "INC-230", "02:30", [("escalation", "failed"), ("alarm-response", "failed")]),
    _d("B-03", "work document", "Maintenance work orders", "Quarterly coolant fitting inspection for rack 4 was deferred twice. Last completed inspection is 7 months old.", "INC-230", "", [("coolant-check", "failed")]),
    _d("B-04", "site photo note", "Photo under rack 4", "Loose hose clamp at the rack inlet with dried coolant residue, older than one night.", "INC-230", "03:00", [("coolant-check", "failed")]),
    _d("B-05", "site note", "Grid dispatch schedule", "Site discharged to the evening peak as scheduled, within rated power.", "INC-230", "19:00"),
    _d("B-06", "site note", "Visitor log", "No visitors after 17:00.", "INC-230", "17:00"),

    _d("P-SW", "procedure", "Switching and racking procedure", "Before racking a breaker: confirm the switching order against the current single-line diagram, test for absence of voltage on the bus, use remote racking where fitted, wear arc-rated PPE, brief the crew.", governs="swgr-b", requires=["switching-order", "voltage-test", "remote-racking", "arc-ppe", "job-briefing"]),
    _d("P-LIFT", "procedure", "Mobile crane lifting procedure", "Every lift needs a lift plan with load weight and rigging, slings inspected before use, and an exclusion zone under the suspended load.", governs="crane-2", requires=["lift-plan", "sling-inspection", "exclusion-zone"]),
    _d("P-BESS", "procedure", "Battery storage alarm and maintenance procedure", "Coolant alarms are answered within 30 minutes, repeated alarms are escalated to the site lead, and coolant fittings are inspected every quarter.", governs="bess-4", requires=["alarm-response", "escalation", "coolant-check"]),
    _d("P-VEH", "procedure", "Vehicle and reversing procedure", "Use a spotter when reversing near energized equipment. Chock wheels on slopes."),
    _d("P-CONF", "procedure", "Confined space entry procedure", "Test the atmosphere before entry and keep an attendant at the opening."),
    _d("R-269", "regulation", "29 CFR 1910.269, de-energizing and testing", "US rule for electric power work: lines and equipment are treated as energized until de-energized, tested and grounded. Summary, not the legal text."),
    _d("R-184", "regulation", "29 CFR 1910.184, slings", "US rule for slings: inspect before each day's use and remove damaged slings from service. Summary, not the legal text."),
    _d("T-01", "training record", "Arc flash refresher", "Crew completed the arc flash refresher 5 months ago. Content covers PPE categories; it does not cover diagram revisions."),
    _d("T-02", "training record", "Rigging qualification", "Rigger qualification is current. Last practical assessment 14 months ago."),

    _d("H-031", "past incident", "Order issued from an old drawing (2025)", "Feeder was found live because the order used a superseded diagram. Action taken: reminder email to planners to check the revision.", when="2025-03-11", obs=[("switching-order", "failed")]),
    _d("H-044", "past incident", "Damaged sling found in use (2025)", "Audit found a cut sling on the crane. Action taken: toolbox talk on inspecting slings.", when="2025-07-02", obs=[("sling-inspection", "failed")]),
    _d("H-052", "past incident", "Repeated nuisance alarms ignored (2026)", "Chiller alarms were acknowledged for two days before a site visit. Action taken: refresher for desk operators on escalation.", when="2026-02-20", obs=[("escalation", "failed")]),
    _d("H-017", "past incident", "Slip on an icy walkway (2024)", "Employee slipped near the gatehouse. Action taken: gritting rota.", when="2024-01-15"),
    _d("H-060", "past incident", "Forklift clipped a cable tray (2026)", "Reversing without a spotter. Action taken: mirrors fitted.", when="2026-05-09"),
]

PRIOR_FIX_LEVEL = {"H-031": ("switching-order", "training"), "H-044": ("sling-inspection", "training"), "H-052": ("escalation", "training")}
