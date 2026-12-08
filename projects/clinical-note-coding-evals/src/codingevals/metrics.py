from __future__ import annotations

from .catalog import CODES, SLICES
from .extract import extract, family_of
from .judge import judge


def run_case(case: dict, version: str, out: dict | None = None) -> dict:
    out = out or extract(case["sentences"], version)
    gold = {g["code"]: g["sentence_idx"] for g in case["gold"]}
    pred = {c["code"]: c for c in out["codes"]}
    held = {c for h in out["held"] for c in h["codes"]}
    predicted = []
    for code, c in pred.items():
        ok, why = judge(c["sentence"], code)
        predicted.append({**c, "correct": code in gold, "judge_supported": ok, "judge_why": why})
    return {"id": case["id"], "slice": case["slice"], "tp": sorted(set(pred) & set(gold)), "fp": sorted(set(pred) - set(gold)),
            "fn": sorted(set(gold) - set(pred)), "predicted": predicted, "held": out["held"], "held_codes": sorted(held),
            "expected": [{"code": k, "sentence_idx": i, "sentence": case["sentences"][i]} for k, i in gold.items()],
            "sentences": case["sentences"], "source": out["source"], "added": case.get("added", False),
            "pass": set(pred) == set(gold)}


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 4), "recall": round(r, 4),
            "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0}


def _fee(codes) -> int:
    return sum(CODES[c]["fee"] for c in codes)


def evaluate(cases: list[dict], version: str) -> dict:
    results = [run_case(c, version) for c in cases]
    per_code = {}
    for code in CODES:
        tp = sum(code in r["tp"] for r in results)
        fp = sum(code in r["fp"] for r in results)
        fn = sum(code in r["fn"] for r in results)
        per_code[code] = {**_prf(tp, fp, fn), "support": tp + fn, "slice": CODES[code]["slice"], "name": CODES[code]["name"]}
    per_slice = {}
    for sl in SLICES:
        rs = [r for r in results if r["slice"] == sl]
        per_slice[sl] = {**_prf(sum(len(r["tp"]) for r in rs), sum(len(r["fp"]) for r in rs), sum(len(r["fn"]) for r in rs)),
                         "cases": len(rs), "cases_exact": sum(r["pass"] for r in rs)}
    tp = [c for r in results for c in r["tp"]]
    fp = [c for r in results for c in r["fp"]]
    fn = [c for r in results for c in r["fn"]]
    gold_fee = _fee(tp) + _fee(fn)
    fp_pred = [p for r in results for p in r["predicted"] if not p["correct"]]
    all_pred = [p for r in results for p in r["predicted"]]
    conf: dict[tuple[str, str], int] = {}
    for r in results:
        for g in r["fn"]:
            same = [f for f in r["fp"] if family_of(f) == family_of(g)]
            key = (g, same[0] if same else "none")
            conf[key] = conf.get(key, 0) + 1
        for f in r["fp"]:
            if not any(family_of(g) == family_of(f) for g in r["fn"]):
                conf[("none", f)] = conf.get(("none", f), 0) + 1
    return {
        "version": version, "cases": len(results), "overall": _prf(len(tp), len(fp), len(fn)), "per_slice": per_slice,
        "per_code": per_code,
        "revenue": {"expected": gold_fee, "captured": _fee(tp), "missed": _fee(fn),
                    "capture_rate": round(_fee(tp) / gold_fee, 4) if gold_fee else 1.0, "compliance_exposure": _fee(fp)},
        "held": sum(len(r["held"]) for r in results),
        "judge": {"supported_rate": round(sum(p["judge_supported"] for p in all_pred) / len(all_pred), 4) if all_pred else 1.0,
                  "false_claims_caught": sum(not p["judge_supported"] for p in fp_pred), "false_claims": len(fp_pred)},
        "confusions": [{"expected": a, "predicted": b, "count": n} for (a, b), n in sorted(conf.items(), key=lambda kv: (-kv[1], kv[0]))],
        "results": results, "model_calls": 0,
    }


def summary(rep: dict) -> dict:
    keep = ("version", "cases", "overall", "per_slice", "revenue", "held", "judge", "confusions")
    return {**{k: rep[k] for k in keep}, "per_code": rep["per_code"]}


