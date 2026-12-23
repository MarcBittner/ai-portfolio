"""Turns call notes into roadmap input. Rules, not a model: every line traces to a quoted customer sentence."""
import re

from .db import Store

CATEGORIES = {
    "Governance and data residency": r"region|residen|access rule|permission|patient|pii|mask|audit",
    "Accuracy, evaluation and trust": r"accura|confidence|trust|wrong|hallucinat|review|sql behind|handwrit|cite|source",
    "Cost control": r"cost|budget|\bcap\b|price|spend|credit",
    "Speed and scale": r"latency|slow|real.?time|throughput|volume|seconds",
    "Connectors and integration": r"connector|integrat|api\b|export|sync|clinical document system",
    "Model choice": r"\bmodel\b|fine.?tun|open.?source|bring our own",
}
BLOCKING = r"cannot|can't|blocker|blocked|\bmust\b|until|before we|before they|deal.?breaker|requir"


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def classify(sentence: str) -> dict:
    low = sentence.lower()
    cats = [c for c, pattern in CATEGORIES.items() if re.search(pattern, low)]
    return {"sentence": sentence, "categories": cats, "blocking": bool(cats) and bool(re.search(BLOCKING, low))}


def roadmap(db: Store) -> dict:
    stake = {r["account_id"]: r["v"] for r in db.rows(
        "SELECT account_id, SUM(annual_value) AS v FROM opportunities WHERE stage < 5 GROUP BY account_id")}
    themes, unsorted = {}, []
    for n in db.rows("SELECT n.account_id, a.name, n.text FROM notes n JOIN accounts a ON a.id = n.account_id "
                     "ORDER BY n.id"):
        for s in sentences(n["text"]):
            c = classify(s)
            if not c["categories"]:
                unsorted.append({"account": n["name"], "sentence": s})
            for cat in c["categories"]:
                t = themes.setdefault(cat, {"theme": cat, "accounts": {}, "quotes": []})
                t["accounts"][n["account_id"]] = t["accounts"].get(n["account_id"], False) or c["blocking"]
                t["quotes"].append({"account": n["name"], "sentence": s, "blocking": c["blocking"]})
    out = [{"theme": t["theme"], "accounts": len(t["accounts"]), "quotes": t["quotes"],
            "pipeline": sum(stake.get(a, 0) for a in t["accounts"]),
            "blocked_pipeline": sum(stake.get(a, 0) for a, blocking in t["accounts"].items() if blocking)}
           for t in themes.values()]
    out.sort(key=lambda t: (-t["blocked_pipeline"], -t["pipeline"], t["theme"]))
    return {"themes": out, "unsorted": unsorted}


def brief_markdown(data: dict) -> str:
    lines = ["# Customer needs for product planning", "",
             "Open pipeline is counted once per theme per account. One account can appear under several themes.", ""]
    for i, t in enumerate(data["themes"], 1):
        lines.append(f"## {i}. {t['theme']}")
        lines.append(f"Accounts: {t['accounts']}. Open pipeline: ${t['pipeline']:,.0f}. "
                     f"Blocked until solved: ${t['blocked_pipeline']:,.0f}.")
        lines += [f"- {q['account']}: \"{q['sentence']}\"{' (blocker)' if q['blocking'] else ''}" for q in t["quotes"]]
        lines.append("")
    return "\n".join(lines)
