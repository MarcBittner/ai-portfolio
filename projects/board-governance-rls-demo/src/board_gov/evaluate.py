"""Scores the extractor against the hand-written answer key in data.py, and the
summary guard against known good and bad model outputs. Offline, reproducible."""

from __future__ import annotations

import sys
from pathlib import Path

from board_gov import data, minutes

GATE = {"item_precision": 0.95, "item_recall": 0.80, "owner_accuracy": 0.95,
        "due_accuracy": 0.95, "decision_precision": 0.80, "decision_recall": 1.0,
        "guard_accuracy": 1.0}

GUARD_CASES = [
    ("Two decisions were taken [L4] [L11].", True),
    ("The board approved a budget of 412,000 [L11].", True),
    ("Tom will send the letter by Friday [L6].", True),
    ("The board approved a budget of 500,000 [L11].", False),
    ("The board approved the budget [L99].", False),
    ("The board approved the budget.", False),
]


def _members(org: str) -> list[dict]:
    return [{"id": data.uid("user", data.email(u["name"])), "name": u["name"],
             "role": u["role"]} for u in data.USERS
            if u["org"] == org and u["role"] in ("chair", "secretary", "member")]


def run() -> dict:
    tp = fp = fn = owner_ok = due_ok = matched = 0
    dtp = dfp = dfn = 0
    per_meeting = []
    for m in data.MEETINGS:
        lines = [{"n": i, "speaker": s, "text": t} for i, (s, t) in enumerate(m["lines"], 1)]
        got = minutes.extract(lines, _members(m["org"]), m["date"])
        gold = {g[0]: g for g in m["gold"]["items"]}
        found = {}
        for it in got["items"]:
            found.setdefault(it["line"], it)
        m_tp = 0
        for line, it in found.items():
            if line in gold:
                m_tp += 1
                matched += 1
                first = it["owner_label"].split()[0] if it["owner_id"] else None
                owner_ok += first == gold[line][1]
                due_ok += it["due"] == gold[line][2]
            else:
                fp += 1
        tp += m_tp
        fn += len(gold) - m_tp
        g_dec = set(m["gold"]["decisions"])
        f_dec = {d["line"] for d in got["decisions"]}
        dtp += len(g_dec & f_dec)
        dfp += len(f_dec - g_dec)
        dfn += len(g_dec - f_dec)
        per_meeting.append({"meeting": m["title"], "gold_items": len(gold),
                            "found_items": len(found), "item_hits": m_tp,
                            "missed": sorted(set(gold) - set(found)),
                            "extra": sorted(set(found) - set(gold))})
    guard_ok = 0
    lines = [{"n": n, "text": t} for n, t in
             enumerate(["x"] * 3 + ["budget approved", "y", "z", "send letter"] + ["q"] * 4
                       + ["The board approves a budget of 412,000"], 1)]
    for text, expect_ok in GUARD_CASES:
        guard_ok += (minutes.check_summary(text, lines) is None) == expect_ok

    def ratio(a: float, b: float) -> float:
        return round(a / b, 3) if b else 1.0

    metrics = {"item_precision": ratio(tp, tp + fp), "item_recall": ratio(tp, tp + fn),
               "owner_accuracy": ratio(owner_ok, matched), "due_accuracy": ratio(due_ok, matched),
               "decision_precision": ratio(dtp, dtp + dfp),
               "decision_recall": ratio(dtp, dtp + dfn),
               "guard_accuracy": ratio(guard_ok, len(GUARD_CASES))}
    gate = {k: metrics[k] >= v for k, v in GATE.items()}
    return {"metrics": metrics, "gate": gate, "passed": all(gate.values()),
            "per_meeting": per_meeting,
            "counts": {"items": tp + fn, "decisions": dtp + dfn, "meetings": len(data.MEETINGS)}}


def render(r: dict) -> str:
    out = ["# Eval: minutes extraction", "",
           f"{r['counts']['meetings']} meetings, {r['counts']['items']} gold action items, "
           f"{r['counts']['decisions']} gold decisions. Synthetic transcripts with a hand-written "
           "answer key, including phrasings the extractor is known to miss.", "",
           "| metric | value | gate | pass |", "|---|---|---|---|"]
    for k, v in r["metrics"].items():
        out.append(f"| {k} | {v} | >= {GATE[k]} | {'yes' if r['gate'][k] else 'NO'} |")
    out += ["", "| meeting | gold | found | hits | missed lines | extra lines |",
            "|---|---|---|---|---|---|"]
    for p in r["per_meeting"]:
        out.append(f"| {p['meeting']} | {p['gold_items']} | {p['found_items']} | {p['item_hits']} "
                   f"| {p['missed'] or '-'} | {p['extra'] or '-'} |")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    res = run()
    text = render(res)
    print(text)
    if "--write" in sys.argv:
        (Path(__file__).resolve().parents[2] / "eval-report.md").write_text(text)
    sys.exit(0 if res["passed"] else 1)
