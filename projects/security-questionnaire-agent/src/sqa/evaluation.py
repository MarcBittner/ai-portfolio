"""Labelled eval: compares retrieval approaches and the confidence gate, per document type, offline."""
import json
import sys
from pathlib import Path

from sqa.answer import answer_question, verify_citations
from sqa.kb import load_json, load_kb
from sqa.retrieve import METHODS, Index

BASELINE = Path(__file__).parent / "data" / "eval_baseline.json"
CONFIGS = [(m, False) for m in METHODS] + [("hybrid", True)]
SHIPPED = ("hybrid", True)


def _correct(item: dict, res) -> bool:
    if item["cat"] == "none" or not res.evidence:
        return False
    if item["gold"] not in {e.section_id for e in res.evidence}:
        return False
    text = res.answer.lower()
    if not all(m in text for m in item["must"]):
        return False
    return item.get("short") is None or (res.short or "").lower() == item["short"]


def _rate(num: int, den: int) -> float | None:
    return round(num / den, 3) if den else None


def run(index: Index, items: list[dict], method: str, gated: bool) -> dict:
    rows = []
    for it in items:
        res = answer_question(index, it["q"], method=method, gated=gated)
        ranked = index.top_ids(it["q"], method, 3)
        rows.append({"item": it, "res": res, "ok": _correct(it, res),
                     "hit1": it.get("gold") == ranked[0], "hit3": it.get("gold") in ranked,
                     "cite_ok": verify_citations(res, index)})
    return summarise(rows)


def _agg(rows: list[dict]) -> dict:
    ans = [r for r in rows if r["item"]["cat"] != "none"]
    una = [r for r in rows if r["item"]["cat"] == "none"]
    auto = [r for r in ans if r["res"].status == "answered"]
    return {
        "answerable": len(ans), "unanswerable": len(una),
        "hit1": _rate(sum(r["hit1"] for r in ans), len(ans)),
        "hit3": _rate(sum(r["hit3"] for r in ans), len(ans)),
        "auto_recall": _rate(sum(r["ok"] and r["res"].status == "answered" for r in ans), len(ans)),
        "auto_precision": _rate(sum(r["ok"] for r in auto), len(auto)),
        "draft_accuracy": _rate(sum(r["ok"] for r in ans), len(ans)),
        "to_review": sum(r["res"].status == "needs_review" for r in ans),
        "abstained_answerable": sum(r["res"].status == "abstain" for r in ans),
        "false_positive": _rate(sum(r["res"].status == "answered" for r in una), len(una)),
        "leaked_to_review": sum(r["res"].status == "needs_review" for r in una),
        "citation_valid": _rate(sum(r["cite_ok"] for r in rows), len(rows)),
    }


def summarise(rows: list[dict]) -> dict:
    cats = sorted({r["item"]["cat"] for r in rows})
    return {
        "overall": _agg(rows),
        "by_split": {s: _agg([r for r in rows if r["item"]["split"] == s]) for s in ("dev", "holdout")},
        "by_type": {c: _agg([r for r in rows if r["item"]["cat"] == c]) for c in cats},
        "failures": [{"id": r["item"]["id"], "q": r["item"]["q"], "status": r["res"].status,
                      "why": r["res"].reason, "got": r["res"].answer[:120]}
                     for r in rows if r["item"]["cat"] != "none" and not r["ok"]],
    }


def evaluate() -> dict:
    sections, _ = load_kb()
    index = Index(sections)
    items = load_json("eval_set.json")
    configs = {f"{m}{'+gate' if g else ''}": run(index, items, m, g) for m, g in CONFIGS}
    shipped = configs["hybrid+gate"]
    return {"n": len(items), "configs": configs, "shipped": "hybrid+gate", "gate": gate(shipped["overall"])}


def gate(overall: dict) -> dict:
    base = json.loads(BASELINE.read_text()) if BASELINE.exists() else None
    if not base:
        return {"pass": None, "checks": [], "note": "no baseline recorded"}
    checks = [
        ("auto_recall >= baseline - 0.03", overall["auto_recall"] >= base["auto_recall"] - 0.03),
        ("auto_precision >= baseline", overall["auto_precision"] >= base["auto_precision"]),
        ("false_positive <= baseline", overall["false_positive"] <= base["false_positive"]),
        ("citation_valid == 1.0", overall["citation_valid"] == 1.0),
    ]
    return {"pass": all(ok for _, ok in checks), "baseline": base,
            "checks": [{"name": n, "pass": ok} for n, ok in checks]}


def main(argv: list[str]) -> int:
    rep = evaluate()
    shipped = rep["configs"][rep["shipped"]]["overall"]
    if "--write-baseline" in argv:
        keys = ("auto_recall", "auto_precision", "false_positive", "citation_valid")
        BASELINE.write_text(json.dumps({k: shipped[k] for k in keys}, indent=1) + "\n")
        rep["gate"] = gate(shipped)
    print(f"{'config':14} hit@1 hit@3 auto-recall auto-prec draft-acc  FP leaked cite")
    for name, c in rep["configs"].items():
        o = c["overall"]
        print(f"{name:14} {o['hit1']:5} {o['hit3']:5} {o['auto_recall']:11} {str(o['auto_precision']):9} "
              f"{o['draft_accuracy']:9} {o['false_positive']:4} {o['leaked_to_review']:6} {o['citation_valid']}")
    print("\nshipped (hybrid+gate) by type:")
    for t, o in rep["configs"][rep["shipped"]]["by_type"].items():
        print(f"  {t:5} recall={o['auto_recall']} prec={o['auto_precision']} review={o['to_review']} "
              f"abst={o['abstained_answerable']} fp={o['false_positive']}")
    for s, o in rep["configs"][rep["shipped"]]["by_split"].items():
        print(f"  split {s}: recall={o['auto_recall']} prec={o['auto_precision']} fp={o['false_positive']}")
    for f in rep["configs"][rep["shipped"]]["failures"]:
        print("  FAIL", f["id"], f["status"], "|", f["why"], "|", f["got"])
    print("gate:", rep["gate"]["pass"], [c for c in rep["gate"]["checks"] if not c["pass"]])
    return 0 if rep["gate"]["pass"] in (True, None) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
