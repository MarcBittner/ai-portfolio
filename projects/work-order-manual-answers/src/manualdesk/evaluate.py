"""Thirty made-up questions through the same search, answer and check as a work order."""
from __future__ import annotations

import json
from pathlib import Path

from manualdesk import corpus, model, service

QUESTIONS = json.loads(Path(__file__).with_name("questions.json").read_text())


def order_for(q: dict) -> corpus.Order:
    return corpus.Order(0, "", "", q["question"], (corpus.Need(q["question"], q["question"]),))


def run() -> dict:
    counts = dict.fromkeys(
        ["answered_right_page", "answered_wrong_page", "refused_rightly", "refused_wrongly",
         "answered_but_not_in_manual"], 0)
    rows, not_recorded = [], 0
    for q in QUESTIONS:
        order = order_for(q)
        text = service.prompt_for(order, "")
        saved = model.recorded(text) if text else None
        if text and not saved:
            not_recorded += 1
        reply = saved["reply"] if saved else ""
        out = service.answer(order, "", lambda _, reply=reply: (reply, 0, 0))
        cited = sorted({s["page"] for s in out["steps"]})
        if out["refused"]:
            verdict = "refused_rightly" if q["page"] is None else "refused_wrongly"
        elif q["page"] is None:
            verdict = "answered_but_not_in_manual"
        else:
            verdict = "answered_right_page" if q["page"] in cited else "answered_wrong_page"
        counts[verdict] += 1
        rows.append({"question": q["question"], "expected": q["page"], "cited": cited, "verdict": verdict})
    return {"total": len(QUESTIONS), "counts": counts, "rows": rows, "not_recorded": not_recorded}


if __name__ == "__main__":
    result = run()
    for row in result["rows"]:
        if not row["verdict"].endswith(("right_page", "rightly")):
            print(row)
    print(result["total"], result["counts"], "not recorded:", result["not_recorded"])
