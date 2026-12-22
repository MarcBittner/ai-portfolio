"""House standards, checked in code. Loss values are the TIA-568 maximums for single-mode links."""
import math

SLACK = 0.10
MAX_FILL = 0.40
DB_PER_KM = 0.5
DB_PER_SPLICE = 0.3
DB_PER_CONNECTOR = 0.75
CONDUITS_IN = [2.067, 3.068, 4.026, 5.047, 6.065]


def conduit_fill(cables: int, od: float, inner: float) -> float:
    return cables * od**2 / inner**2


def loss_db(km: float, splices: int, connectors: int) -> float:
    return round(km * DB_PER_KM + splices * DB_PER_SPLICE + connectors * DB_PER_CONNECTOR, 2)


def next_conduit(cables: int, od: float, inner: float) -> float | None:
    return next((c for c in CONDUITS_IN if c > inner and conduit_fill(cables, od, c) <= MAX_FILL), None)


def findings(p: dict) -> list[dict]:
    out = []

    def add(code, group, standard, evidence, fix):
        out.append({"code": code, "group": group, "standard": standard, "evidence": evidence, "fix": fix})

    if p["bom_rev"] != p["drawing_rev"]:
        add("BOM-REV", "Documentation", "BOM revision matches drawing revision",
            f"Drawings are rev {p['drawing_rev']}, BOM is rev {p['bom_rev']}",
            f"Reissue BOM at rev {p['drawing_rev']}")
    need = math.ceil(round(p["route_ft"] * (1 + SLACK), 3))
    if p["bom_ft"] < need:
        add("BOM-QTY", "Materials", "BOM cable covers route plus 10% slack",
            f"Route {p['route_ft']:,} ft needs {need:,} ft, BOM has {p['bom_ft']:,} ft",
            f"Set BOM cable to {need:,} ft")
    fill = conduit_fill(p["cables"], p["cable_od_in"], p["conduit_id_in"])
    if fill > MAX_FILL:
        bigger = next_conduit(p["cables"], p["cable_od_in"], p["conduit_id_in"])
        add("FILL", "Constructability", "Conduit fill at or under 40%",
            f"{p['cables']} cables of {p['cable_od_in']} in. in {p['conduit_id_in']} in. conduit fill {fill:.0%}",
            f"Upsize conduit to {bigger} in. inside diameter" if bigger else "Add a second conduit")
    loss = loss_db(p["fiber_km"], p["splices"], p["connector_pairs"])
    if loss > p["budget_db"]:
        add("LOSS", "Constructability", "Link loss within budget",
            f"{p['splices']} splices and {p['connector_pairs']} connector pairs give {loss} dB, "
            f"budget {p['budget_db']} dB",
            "Replace one connector pair with a fusion splice")
    if p["open_rfi"]:
        add("RFI", "Documentation", "No open RFI at release", p["open_rfi"], "Record the RFI answer")
    if not p["redline_done"]:
        add("REDLINE", "Documentation", "Redlines are in the drawing set", p["redline"],
            "Mark redline incorporated")
    if not p["submittal_ok"]:
        add("SUBMITTAL", "Documentation", "Submittals approved", f"{p['submittal']}: not approved",
            "Record submittal approval")
    if p["hyperscale"] and not p["second_review"]:
        add("PEER", "Technical oversight", "Hyperscale package has a second engineer's review",
            "No second reviewer has signed", "Sign second review")
    return out


def apply_fix(p: dict, code: str) -> None:
    if code == "BOM-REV":
        p["bom_rev"] = p["drawing_rev"]
    elif code == "BOM-QTY":
        p["bom_ft"] = math.ceil(round(p["route_ft"] * (1 + SLACK), 3))
    elif code == "FILL":
        bigger = next_conduit(p["cables"], p["cable_od_in"], p["conduit_id_in"])
        if bigger:
            p["conduit_id_in"] = bigger
        else:
            p["cables"] -= 1
    elif code == "LOSS":
        p["connector_pairs"] -= 1
        p["splices"] += 1
    elif code == "RFI":
        p["open_rfi"] = ""
    elif code == "REDLINE":
        p["redline_done"] = True
    elif code == "SUBMITTAL":
        p["submittal_ok"] = True
    elif code == "PEER":
        p["second_review"] = "Second engineer"


def workload(packages: list[dict], engineers: list[dict]) -> list[dict]:
    out = []
    for e in engineers:
        mine = sorted((p for p in packages if p["engineer"] == e["id"] and not p["released"]),
                      key=lambda p: p["due_days"])
        hours = sum(p["hours"] for p in mine)
        out.append({**e, "assigned": hours, "load": round(100 * hours / e["hours"]),
                    "packages": [p["id"] for p in mine],
                    "specialty_gaps": [p["id"] for p in mine if p["discipline"] not in e["skills"]]})
    return out
