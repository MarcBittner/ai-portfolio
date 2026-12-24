"""Invented sites, requirements, test results and failure modes."""

PACKAGE = ["Drawings", "Bill of materials", "Cost model", "Lead time", "Software build",
           "Verification plan", "Commissioning procedure", "Spares and maintenance plan"]


def block(id, name, n, k, mtbf, repair, lead, spares, evidence):
    return {"id": id, "name": name, "installed": n, "needed": k, "mtbf_h": mtbf, "repair_h": repair,
            "lead_h": lead, "spares": spares, "evidence": evidence}


def req(id, need, text, method, op, limit, unit, measured):
    return {"id": id, "need": need, "text": text, "method": method, "op": op, "limit": limit,
            "unit": unit, "measured": measured}


def fmea(id, block_id, mode, severity, occurrence, detection, mitigation, verified):
    return {"id": id, "block": block_id, "mode": mode, "severity": severity, "occurrence": occurrence,
            "detection": detection, "mitigation": mitigation, "verified": verified}


SITES = [
    {
        "id": "dc",
        "title": "Data hall, 20 MW critical load",
        "blurb": "Grid-forming battery plus gas engines behind the meter. The customer is promised 99.90% availability.",
        "guarantee": 99.90,
        "package": PACKAGE,
        "blocks": [
            block("BAT", "Battery strings", 12, 11, 30000, 24, 1440, 1, "field"),
            block("PCS", "Power conversion units", 6, 6, 40000, 8, 1008, 0, "field"),
            block("GEN", "Gas engine generators", 5, 4, 4000, 30, 720, 1, "field"),
            block("MGC", "Microgrid controller pair", 2, 1, 50000, 4, 336, 1, "test"),
            block("XFR", "Main step-up transformer", 1, 1, 1000000, 72, 8760, 0, "datasheet"),
        ],
        "needs": [
            ("N1", "Critical load stays up when the utility feed is lost."),
            ("N2", "The battery covers the load until the engines take over, at least 15 minutes."),
            ("N3", "The operator sees a failed block within one minute."),
            ("N4", "The site meets grid ride-through rules at the point of connection."),
        ],
        "requirements": [
            req("R1", "N1", "Transfer to island mode shall complete within 100 ms.", "test", "<=", 100, "ms", 210),
            req("R2", "N2", "The battery shall carry 20 MW for at least 15 minutes at end of life.", "analysis",
                ">=", 15, "min", 19),
            req("R3", "N3", "A block fault shall reach the operator screen within 60 s.", "test", "<=", 60, "s", 22),
            req("R4", "N4", "Voltage ride-through shall hold for at least 160 ms at zero volts.", "test",
                ">=", 160, "ms", None),
        ],
        "fmea": [
            fmea("F1", "PCS", "Converter trip during island transfer drops the bus", 9, 4, 5,
                 "Retune grid-forming droop and repeat the transfer test", False),
            fmea("F2", "BAT", "Cell thermal runaway in one enclosure", 10, 2, 3,
                 "Spacing and gas detection per the fire test report", True),
            fmea("F3", "MGC", "Both controllers act as primary", 8, 2, 4, "Hardware watchdog and arbitration", True),
        ],
    },
    {
        "id": "hospital",
        "title": "Hospital campus microgrid",
        "blurb": "Battery, solar and two diesel sets. The guarantee is 99.50% and the order is still a quotation.",
        "guarantee": 99.50,
        "package": PACKAGE,
        "blocks": [
            block("BAT", "Battery strings", 5, 4, 30000, 24, 1440, 1, "field"),
            block("PCS", "Power conversion units", 3, 2, 40000, 8, 1008, 1, "field"),
            block("GEN", "Diesel generators", 2, 1, 3000, 24, 336, 1, "field"),
            block("MGC", "Microgrid controller", 1, 1, 100000, 4, 336, 1, "test"),
        ],
        "needs": [
            ("N1", "Operating rooms keep power through a utility outage."),
            ("N2", "Solar output does not push the islanded bus out of frequency limits."),
        ],
        "requirements": [
            req("R1", "N1", "Essential load shall be restored within 10 s of utility loss.", "test", "<=", 10, "s", None),
            req("R2", "N2", "Islanded frequency shall stay within 0.5 Hz of nominal.", "simulation", "<=", 0.5,
                "Hz", 0.3),
        ],
        "fmea": [
            fmea("F1", "GEN", "Generator fails to start on demand", 9, 3, 3, "Monthly loaded start test", True),
            fmea("F2", "MGC", "Controller loses the breaker status signal", 7, 3, 4, "Redundant auxiliary contact", False),
        ],
    },
    {
        "id": "peak",
        "title": "Factory peak shaving",
        "blurb": "A standard battery block cutting demand charges. The guarantee is 98.00%.",
        "guarantee": 98.00,
        "package": PACKAGE,
        "blocks": [
            block("BAT", "Battery strings", 4, 4, 30000, 24, 1440, 1, "field"),
            block("PCS", "Power conversion units", 2, 2, 40000, 8, 1008, 1, "field"),
            block("EMS", "Energy management software host", 1, 1, 20000, 4, 168, 1, "test"),
        ],
        "needs": [("N1", "Site demand stays under the contracted peak.")],
        "requirements": [
            req("R1", "N1", "Dispatch shall respond to a demand signal within 5 s.", "test", "<=", 5, "s", 1.8),
        ],
        "fmea": [fmea("F1", "EMS", "Stale meter data causes a missed peak", 6, 4, 3, "Data age alarm and safe dispatch", True)],
    },
]

SAMPLE_NEEDS = [
    "The operator must see a lost cooling loop within 30 seconds.",
    "Recharge the battery to full in no more than 4 hours after an outage.",
    "The system should be very reliable for the customer.",
]
