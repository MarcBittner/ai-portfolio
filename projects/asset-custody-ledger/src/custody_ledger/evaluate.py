"""Regression eval: 240 generated intake records with injected faults and near-miss clean controls,
scored per flag code on the offline path. The generator was written next to the rules, so this is a
regression guard, not a benchmark."""

from __future__ import annotations

import random
from typing import Any

from . import data, review

GATE = 0.95
SKUS = list(data.SPECS)
GOOD = {
    "gold-1kg": "1 kg cast bar, serial {s}, assay card present.",
    "gold-100g": "100 g bar, serial {s}, sealed.",
    "watch-diver": "Diver watch HD-4100, serial {s}. Original dial and bracelet, full service history.",
    "card-graded": "Graded card in slab, grade {g}, cert {s}. Original owner paperwork.",
}
CLEAN_EXTRA = [
    "No repairs, original dial, never refinished.", "Not replaced, not restored.",
    "Buyer is not in a hurry.", "Receipt and invoice attached.", "Stored without any alteration.",
    "Surface lightly scratched in transit.", "Packed in the original box.",
]
FAULT_TEXT = {
    "text_alteration": ["Dial replaced during service.", "Bracelet is non-original.", "Bar was refinished."],
    "text_provenance_gap": ["Sold on behalf of a third party.", "No paperwork available.", "No receipt."],
    "text_pressure": ["Seller asks to skip inspection.", "Seller is in a hurry.", "Urgent, please rush."],
}
FAULTS = ["weight_out_of_tolerance", "fineness_mismatch", "serial_format", "serial_duplicate",
          "kyc_not_verified", "value_implausible", "text_serial_mismatch", "text_weight_mismatch",
          "text_grade_mismatch", *FAULT_TEXT]
EXISTING = "NV100001"


def _serial(sku: str, rnd: random.Random) -> str:
    if sku.startswith("gold"):
        return f"NV{rnd.randint(300000, 399999)}"
    if sku == "watch-diver":
        return "".join(rnd.choice("ABCDEFGHJKLMNPQRSTUVWXYZ0123456789") for _ in range(7)) + "7"
    return str(rnd.randint(10_000_000, 99_999_999))


CONFLICT = [{"serial_format", "serial_duplicate", "text_serial_mismatch"},
            {"weight_out_of_tolerance", "text_weight_mismatch"}]


def _applicable(sku: str) -> list[str]:
    out = list(FAULTS)
    if not data.SPECS[sku]["fineness"]:
        out.remove("fineness_mismatch")
    if sku != "card-graded":
        out.remove("text_grade_mismatch")
    return out


def _pick(rnd: random.Random, sku: str) -> list[str]:
    pool = _applicable(sku)
    first = rnd.choice(pool)
    picked = [first]
    if rnd.random() < 0.4:
        second = rnd.choice(pool)
        if not any(first in g and second in g for g in CONFLICT) and second != first:
            picked.append(second)
    return picked


def _apply(f: str, i: dict[str, Any], note: str, serial: str, spec: dict[str, Any],
           rnd: random.Random) -> str:
    sku = i["sku"]
    if f == "weight_out_of_tolerance":
        i["weight_g"] = round(spec["weight_g"] - spec["tol_g"] * rnd.uniform(1.5, 4), 2)
    elif f == "fineness_mismatch":
        i["fineness"] = 0.9990
    elif f in ("serial_format", "serial_duplicate"):
        i["serial"] = "X-" + serial[:3] if f == "serial_format" else EXISTING
        note = note.replace(serial, i["serial"])
    elif f == "kyc_not_verified":
        i["account"] = "ACC-3"
    elif f == "value_implausible":
        i["value_usd"] *= 3
    elif f == "text_serial_mismatch":
        last = serial[-1]
        note = note.replace(serial, serial[:-1] + ("1" if last != "1" else "2"))
    elif f == "text_weight_mismatch":
        if sku == "gold-1kg":
            note = note.replace("1 kg", "100 g")
        elif sku == "gold-100g":
            note = note.replace("100 g", "1 kg")
        else:
            note += " Weighs 1 kg."
    elif f == "text_grade_mismatch":
        note = note.replace(f"grade {i['grade']}", f"grade {i['grade'] - 1}")
    else:
        note += " " + rnd.choice(FAULT_TEXT[f])
    return note


def make(n: int = 240, seed: int = 11) -> list[dict[str, Any]]:
    rnd = random.Random(seed)
    cases = []
    for k in range(n):
        sku = SKUS[k % len(SKUS)]
        spec = data.SPECS[sku]
        serial = _serial(sku, rnd)
        grade = rnd.randint(7, 10) if sku == "card-graded" else None
        w = round(spec["weight_g"] + rnd.uniform(-0.9, 0.9) * spec["tol_g"], 2)
        fin = spec["fineness"]
        val = int(w * fin * data.PRICE_PER_G_GOLD) if fin else sum(spec["value_range"]) // 2
        note = GOOD[sku].format(s=serial, g=grade)
        i = {"id": f"EV-{k:03d}", "account": "ACC-1", "sku": sku, "serial": serial, "weight_g": w,
             "fineness": fin, "value_usd": val, "grade": grade}
        want = set() if k % 3 == 0 else set(_pick(rnd, sku))
        for f in sorted(want):
            note = _apply(f, i, note, serial, spec, rnd)
        if not want:
            note += " " + rnd.choice(CLEAN_EXTRA)
        i["note"] = note
        cases.append({"intake": i, "want": want})
    return cases


def run() -> dict[str, Any]:
    cases = make()
    stats = {c: {"tp": 0, "fp": 0, "fn": 0} for c in review.rules.FLAGS}
    verdict_ok = 0
    for c in cases:
        i = c["intake"]
        r = review.run(i, data.ACCOUNTS[i["account"]]["kyc"], {EXISTING})
        got = {f["code"] for f in r["flags"]}
        for code in stats:
            stats[code]["tp"] += code in got and code in c["want"]
            stats[code]["fp"] += code in got and code not in c["want"]
            stats[code]["fn"] += code not in got and code in c["want"]
        verdict_ok += (r["recommendation"] == "verify") == (not c["want"])
    per = {}
    for code, s in stats.items():
        p = s["tp"] / (s["tp"] + s["fp"]) if s["tp"] + s["fp"] else 1.0
        rc = s["tp"] / (s["tp"] + s["fn"]) if s["tp"] + s["fn"] else 1.0
        per[code] = {**s, "precision": round(p, 3), "recall": round(rc, 3),
                     "support": s["tp"] + s["fn"]}
    clean = sum(1 for c in cases if not c["want"])
    ok = all(v["precision"] >= GATE and v["recall"] >= GATE for v in per.values()) and verdict_ok == len(cases)
    return {"cases": len(cases), "clean_controls": clean, "per_flag": per, "gate": GATE,
            "verdict_agreement": round(verdict_ok / len(cases), 3), "passed": ok,
            "note": "Offline path only (rules and text rules). The generator shares its vocabulary "
                    "with the text rules, so a model reply is not scored here."}


if __name__ == "__main__":
    r = run()
    print(f"{r['cases']} cases, {r['clean_controls']} clean, verdict agreement {r['verdict_agreement']}")
    for k, v in r["per_flag"].items():
        print(f"{k:26} tp={v['tp']:3} fp={v['fp']:3} fn={v['fn']:3} p={v['precision']} r={v['recall']}")
    print("PASSED" if r["passed"] else "FAILED")
    raise SystemExit(0 if r["passed"] else 1)
