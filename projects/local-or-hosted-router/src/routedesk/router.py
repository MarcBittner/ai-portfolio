"""Complexity score from the request text plus how the local model did on that kind of request (dev half only)."""
import json
import math
import re
from functools import lru_cache
from pathlib import Path

from .checks import passed

DATA = Path(__file__).resolve().parents[2] / "data"
DEFAULT_THRESHOLD = 20
KINDS = {
    "po-extract": "Purchase order line extraction",
    "ticket-triage": "Integration ticket triage",
    "contract-rule": "Contract and access rules",
    "sql": "SQL over orders",
    "regex": "Validation regex",
    "uom-math": "Unit of measure arithmetic",
    "java-read": "Reading Java code",
    "maven-resolve": "Maven version resolution",
    "other": "Something else",
}


@lru_cache
def tasks() -> list[dict]:
    return json.loads((DATA / "tasks.json").read_text())


@lru_cache
def results(model: str) -> dict:
    return json.loads((DATA / f"results-{model}.json").read_text())


@lru_cache
def outcomes() -> dict[str, dict[str, bool]]:
    return {t["id"]: {m: passed(t["check"], results(m)["answers"][t["id"]]["answer"]) for m in ("local", "hosted")} for t in tasks()}


@lru_cache
def kind_fail_rate(kind: str) -> float:
    rows = [t for t in tasks() if t["split"] == "dev" and t["kind"] == kind]
    if not rows:
        return 0.5
    return sum(not outcomes()[t["id"]]["local"] for t in rows) / len(rows)


def score(prompt: str, kind: str) -> tuple[int, list[dict]]:
    rate = kind_fail_rate(kind)
    label = "a kind with no measurements" if kind not in KINDS or kind == "other" else f"local model failed {round(rate * 100)}% of this kind (dev half)"
    reasons = [{"points": math.floor(rate * 60 + 0.5), "why": label}]
    conditions = len(re.findall(r"\b(if|unless|except|but|then|after|never|instead)\b", prompt, re.I))
    if conditions:
        reasons.append({"points": min(conditions, 3) * 3, "why": f"{conditions} condition words"})
    numbers = len(re.findall(r"\d+(?:\.\d+)?", prompt))
    if numbers >= 4:
        reasons.append({"points": 6, "why": f"{numbers} numbers to keep track of"})
    if "```" in prompt:
        reasons.append({"points": 10, "why": "contains a code block"})
    if len(prompt) > 300:
        reasons.append({"points": 5, "why": "longer than 300 characters"})
    return min(100, sum(r["points"] for r in reasons)), reasons


def route(prompt: str, kind: str, threshold: int = DEFAULT_THRESHOLD) -> dict:
    total, reasons = score(prompt, kind)
    return {"route": "hosted" if total >= threshold else "local", "score": total, "threshold": threshold, "reasons": reasons}


def evaluate(threshold: int = DEFAULT_THRESHOLD, split: str = "test") -> dict:
    rows = []
    for t in tasks():
        if split != "all" and t["split"] != split:
            continue
        decision = route(t["prompt"], t["kind"], threshold)
        ok = outcomes()[t["id"]]
        rows.append({"id": t["id"], "kind": t["kind"], "prompt": t["prompt"], "score": decision["score"], "route": decision["route"],
                     "local_ok": ok["local"], "hosted_ok": ok["hosted"], "routed_ok": ok[decision["route"]],
                     "local_answer": results("local")["answers"][t["id"]]["answer"]})
    n = len(rows)
    return {
        "threshold": threshold, "split": split, "tasks": n,
        "all_local_pass": sum(r["local_ok"] for r in rows), "all_hosted_pass": sum(r["hosted_ok"] for r in rows),
        "routed_pass": sum(r["routed_ok"] for r in rows), "sent_to_hosted": sum(r["route"] == "hosted" for r in rows),
        "models": {m: {"model": results(m)["model"], "measured": results(m)["measured"]} for m in ("local", "hosted")},
        "rows": rows,
    }
