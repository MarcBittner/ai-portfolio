"""Offline eval against the labelled answer key, per document type, with a regression gate.

    python -m dmemo.evalrun [--variant NAME] [--write-baseline]
"""

import json
import sys
from pathlib import Path

from dmemo.corpus import BUNDLES, DEFAULT_TENANT, KEY
from dmemo.extract import VARIANTS, Config, extract_term, verify
from dmemo.index import Index
from dmemo.terms import BY_KEY

BASELINE = Path(__file__).resolve().parents[2] / "eval" / "baseline.json"
_cache: dict[str, dict] = {}


def _group(index: Index, key: str) -> str:
    k = KEY[key]
    return index.docs[k["doc"]].dtype if k.get("doc") else BY_KEY[key].eval_type or BY_KEY[key].dtypes[0]


def run(variant: str = "full") -> dict:
    if variant in _cache:
        return _cache[variant]
    cfg: Config = VARIANTS[variant]
    index = Index(BUNDLES[DEFAULT_TENANT](), ocr_repair=cfg.ocr_repair)
    groups: dict[str, dict] = {}
    slices = {"clean": [0, 0], "scanned": [0, 0]}
    cases = []
    for key, k in KEY.items():
        g = groups.setdefault(_group(index, key), dict(terms=0, expected=0, tp=0, routed=0, fp=0,
                                                       correct_abstain=0, retrieval_hit=0))
        c = extract_term(index, BY_KEY[key], cfg)
        g["terms"] += 1
        found = c["status"] == "found"
        if found and not verify(index, {**c, "raw": c["quote"]}):
            found = False
        if k["value"] is None:
            outcome = "fp" if found else "correct_abstain"
        else:
            g["expected"] += 1
            scan = index.docs[k["doc"]].pages[k["page"] - 1].info["scan"]
            slices["scanned" if scan else "clean"][1] += 1
            g["retrieval_hit"] += any(r["doc"] == k["doc"] and r["page"] == k["page"] for r in c["retrieved"])
            if found and c["value"] == k["value"] and c["doc"] == k["doc"] and c["page"] == k["page"]:
                outcome = "tp"
                slices["scanned" if scan else "clean"][0] += 1
            else:
                outcome = "fp" if found else "routed"
        g[outcome] += 1
        cases.append({"term": key, "group": _group(index, key), "expected": k["value"], "got": c.get("value"),
                      "status": c["status"], "outcome": outcome})
    rows = []
    for name, g in sorted(groups.items()):
        rows.append({"type": name, **g, "recall": round(g["tp"] / g["expected"], 3) if g["expected"] else None,
                     "fp_rate": round(g["fp"] / g["terms"], 3)})
    res = {"variant": variant, "rows": rows, "cases": cases,
           "slices": {k: {"found": v[0], "expected": v[1], "recall": round(v[0] / v[1], 3) if v[1] else None}
                      for k, v in slices.items()}}
    res["gate"] = gate(res)
    _cache[variant] = res
    return res


def gate(res: dict) -> dict:
    base = json.loads(BASELINE.read_text())["rows"] if BASELINE.exists() else []
    by = {r["type"]: r for r in base}
    problems = []
    for r in res["rows"]:
        b = by.get(r["type"])
        if not b:
            continue
        if (r["recall"] or 0) < (b["recall"] or 0):
            problems.append(f"{r['type']}: recall {b['recall']:.3f} -> {r['recall']:.3f}")
        if r["fp_rate"] > b["fp_rate"]:
            problems.append(f"{r['type']}: false-positive rate {b['fp_rate']:.3f} -> {r['fp_rate']:.3f}")
    return {"passed": not problems and bool(base), "problems": problems, "baseline_present": bool(base)}


def table(res: dict) -> str:
    out = [f"variant: {res['variant']}",
           f"{'type':<17}{'terms':>6}{'expected':>9}{'found':>6}{'recall':>8}{'routed':>7}{'FP':>4}{'FP rate':>9}"]
    for r in res["rows"]:
        rc = "-" if r["recall"] is None else f"{r['recall']:.3f}"
        out.append(f"{r['type']:<17}{r['terms']:>6}{r['expected']:>9}{r['tp']:>6}{rc:>8}{r['routed']:>7}{r['fp']:>4}"
                   f"{r['fp_rate']:>9.3f}")
    s = res["slices"]
    out.append(f"clean pages recall {s['clean']['recall']}  scanned pages recall {s['scanned']['recall']}")
    g = res["gate"]
    out.append("gate: PASS" if g["passed"] else "gate: FAIL " + "; ".join(g["problems"]))
    return "\n".join(out)


if __name__ == "__main__":
    args = sys.argv[1:]
    v = args[args.index("--variant") + 1] if "--variant" in args else "full"
    r = run(v)
    if "--write-baseline" in args:
        BASELINE.parent.mkdir(exist_ok=True)
        BASELINE.write_text(json.dumps({"rows": r["rows"], "slices": r["slices"]}, indent=1) + "\n")
        r["gate"] = gate(r)
    print(table(r))
    sys.exit(0 if r["gate"]["passed"] else 1)
