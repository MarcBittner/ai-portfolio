"""Offline eval on the rules path: mapping accuracy and per-check detection on seeded defects."""

import json
import sys

from . import build, mapping, parse, recon

GATE = {"map_confident_precision": 1.0, "detect_recall": 1.0, "detect_precision": 1.0,
        "map_coverage": 0.85, "map_candidates_hold_truth": 1.0}

MAP_SET = [
    ("Mobilization / general conditions", "23 05 00"), ("Bonds, permits and submittals", "23 05 00"),
    ("Insulation - duct and pipe", "23 07 00"), ("Pipe jacket and duct wrap", "23 07 00"),
    ("Sheet metal ductwork, level 2", "23 31 00"), ("Duct fittings and hangers", "23 31 00"),
    ("Dampers", "23 31 00"), ("VAV boxes", "23 36 00"), ("Reheat terminal units", "23 36 00"),
    ("AHU-1 and AHU-2, coils and fans", "23 73 00"), ("Air handling unit install", "23 73 00"),
    ("Rooftop unit RTU-1 equipment on site", "23 81 00"), ("Split system condenser", "23 81 00"),
    ("DDC controls and BACnet integration", "23 09 00"), ("Sensors and DDC wiring", "23 09 00"),
    ("TAB - air flow balancing report", "23 05 93"), ("Testing and balancing", "23 05 93"),
    ("Startup, training and closeout manuals", "01 77 00"), ("Commissioning and warranty", "01 77 00"),
    ("As-built drawings", "01 77 00"),
    ("Roof equipment startup", "23 81 00"), ("Balancing and commissioning", "23 05 93"),
]

CONSEQUENCES = {"RETAINAGE": {"WAIVER_AMOUNT"}}


def map_eval() -> dict:
    conf = right = amb = held = 0
    for desc, want in MAP_SET:
        r = mapping.classify(desc)
        if r["status"] == "confident":
            conf += 1
            right += r["code"] == want
        elif r["status"] == "ambiguous":
            amb += 1
            held += want in r["candidates"]
    n = len(MAP_SET)
    return {"n": n, "confident": conf, "ambiguous": amb, "unmapped": n - conf - amb,
            "confident_precision": right / conf if conf else 0.0, "coverage": conf / n,
            "candidates_hold_truth": held / amb if amb else 1.0}


def detect_eval(disable: tuple[str, ...] = ()) -> dict:
    cases = [(d, [d]) for d in build.DEFECTS]
    cases.append(("clean", []))
    tp = fp = fn = 0
    rows = []
    for name, seeded in cases:
        app = parse.parse(build.render(build.with_defects(seeded)))
        got = {f["check"] for f in recon.reconcile(app, map_lines=False, disable=disable)["findings"]}
        want = set(seeded) | CONSEQUENCES.get(name, set())
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)
        rows.append({"case": name, "expected": sorted(want), "found": sorted(got),
                     "ok": got == want})
    return {"cases": rows, "recall": tp / (tp + fn) if tp + fn else 1.0,
            "precision": tp / (tp + fp) if tp + fp else 1.0}


def run(disable: tuple[str, ...] = ()) -> dict:
    m, d = map_eval(), detect_eval(disable)
    metrics = {"map_confident_precision": m["confident_precision"], "map_coverage": m["coverage"],
               "map_candidates_hold_truth": m["candidates_hold_truth"],
               "detect_recall": d["recall"], "detect_precision": d["precision"]}
    failed = [k for k, v in GATE.items() if metrics[k] < v]
    return {"mapping": m, "detection": d, "metrics": metrics, "gate": GATE, "failed": failed,
            "passed": not failed, "disabled": list(disable)}


if __name__ == "__main__":
    off = tuple(a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--disable="))
    out = run(off)
    print(json.dumps({k: out[k] for k in ("metrics", "failed", "passed")}, indent=2))
    sys.exit(0 if out["passed"] else 1)
