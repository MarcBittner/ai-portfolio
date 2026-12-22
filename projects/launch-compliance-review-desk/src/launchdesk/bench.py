import json
import statistics
import time

from .answer import CONFIGS, ask
from .corpus import DATA
from .retrieval import Index

QUESTIONS = json.loads((DATA / "questions.json").read_text())
CLASSES = ("direct", "paraphrase", "multi_section", "unanswerable")


def score(case: dict, result: dict) -> dict:
    if case["class"] == "unanswerable":
        return {"recall": None, "cited": None, "fact": None, "success": not result["found"]}
    gold = set(case["gold"])
    recall = len(gold & {h["id"] for h in result["hits"]}) / len(gold)
    cited = bool({a["section"] for a in result["answer"]} & gold)
    fact = case["expect"].lower() in " ".join(a["text"] for a in result["answer"]).lower()
    return {"recall": recall, "cited": cited, "fact": fact, "success": cited and fact}


def mean(values) -> float | None:
    values = [float(v) for v in values if v is not None]
    return round(sum(values) / len(values), 3) if values else None


def run(index: Index) -> dict:
    out = []
    for mode, label in CONFIGS.items():
        rows, times = [], []
        for case in QUESTIONS:
            start = time.perf_counter()
            result = ask(index, case["q"], mode)
            times.append((time.perf_counter() - start) * 1000)
            rows.append({"class": case["class"], "q": case["q"], "found": result["found"], **score(case, result)})
        out.append(
            {
                "mode": mode,
                "label": label,
                "recall": mean(r["recall"] for r in rows),
                "cited": mean(r["cited"] for r in rows),
                "fact": mean(r["fact"] for r in rows),
                "success": mean(r["success"] for r in rows),
                "p50_ms": round(statistics.median(times), 2),
                "by_class": {c: [sum(r["success"] for r in rows if r["class"] == c),
                                 sum(r["class"] == c for r in rows)] for c in CLASSES},
                "failures": [{"q": r["q"], "class": r["class"], "answered": r["found"]} for r in rows if not r["success"]],
            }
        )
    return {"questions": len(QUESTIONS), "configs": out}
