import math

from pkgdesk.standards import OPS

BREAKERS = [15, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 125, 150, 175, 200, 225, 250, 300, 350, 400, 450,
            500, 600, 700, 800, 1000, 1200, 1600, 2000, 2500, 3000, 4000]

# copper, 75 C column, illustrative values: label, ampacity A, ohm per 1000 ft
TABLE = [("4 AWG", 85, 0.308), ("3 AWG", 100, 0.245), ("2 AWG", 115, 0.194), ("1 AWG", 130, 0.154),
         ("1/0 AWG", 150, 0.122), ("2/0 AWG", 175, 0.0967), ("3/0 AWG", 200, 0.0766), ("4/0 AWG", 230, 0.0608),
         ("250 kcmil", 255, 0.0515), ("300 kcmil", 285, 0.0429), ("350 kcmil", 310, 0.0367),
         ("400 kcmil", 335, 0.0321), ("500 kcmil", 380, 0.0258), ("600 kcmil", 420, 0.0214),
         ("750 kcmil", 475, 0.0171), ("1000 kcmil", 545, 0.0129)]


def current(kw: float, std: dict) -> float:
    p = kw * 1000
    if std["phase"] == "dc":
        return p / std["voltage_v"]
    return p / (math.sqrt(3) * std["voltage_v"] * std["power_factor"])


def drop_pct(amps_per_set: float, length_ft: float, ohm_kft: float, std: dict) -> float:
    r = ohm_kft * length_ft / 1000
    k = 2 if std["phase"] == "dc" else math.sqrt(3)
    return k * amps_per_set * r / std["voltage_v"] * 100


def size(kw: float, length_ft: float, std: dict) -> dict:
    amps = current(kw, std)
    design = amps * std["continuous_factor"]
    breaker = next((b for b in BREAKERS if b >= design), None)
    row = {"kw": kw, "length_ft": length_ft, "amps": round(amps, 1), "design_a": round(design, 1),
           "breaker_a": breaker, "conductor": None, "sets": None, "drop_pct": None, "load_pct": None, "ok": False}
    if breaker is None:
        row["reason"] = "no standard breaker large enough"
        return row
    need = breaker if std["conductor_protected_by_breaker"] else design
    for sets in range(1, int(std["max_parallel"]) + 1):
        for label, amp, ohm in TABLE:
            rated = amp * std["derate"] * sets
            if rated < need:
                continue
            d = drop_pct(amps / sets, length_ft, ohm, std)
            if d <= std["max_drop_pct"]:
                row.update(conductor=label, sets=sets, drop_pct=round(d, 2), load_pct=round(design / rated * 100, 1), ok=True)
                return row
    row["reason"] = f"no conductor within {std['max_parallel']} parallel sets meets the {std['max_drop_pct']}% drop limit"
    return row


def evaluate_rules(row: dict, std: dict) -> list[dict]:
    hits = []
    for r in std["rules"]:
        v = row.get(r["field"])
        if v is not None and OPS[r["op"]](v, r["value"]):
            hits.append({"rule": r.get("name", "rule"), "severity": r["severity"],
                         "detail": f"{r['field']} {v} {r['op']} {r['value']}"})
    return hits


def label(row: dict) -> str:
    if not row["ok"]:
        return "unsized"
    return row["conductor"] if row["sets"] == 1 else f"{row['sets']} x {row['conductor']}"
