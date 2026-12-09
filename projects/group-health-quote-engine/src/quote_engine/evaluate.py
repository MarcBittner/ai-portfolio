"""Two labelled sets, scored separately: premiums worked out by hand, and drafts a person marked good or bad."""
from __future__ import annotations

from . import data, engine, note

H = data.H
# (name, census, plan, expected monthly premium). Worked by hand from the rate book.
PRICING = [
    # 2 enrolled, Austin: 380 x 1.000 x 0.95 x 1.06 = 382.66 each
    ("two young employees", H + "a,enrolled,22,78701,,\nb,enrolled,24,78701,,", "silver", "$765.32"),
    # New York: 300 x 1.180 x 1.15 x 1.06 = 431.53; spouse the same
    ("couple plus single", H + "a,enrolled,30,10001,30,\nb,enrolled,30,10001,,", "bronze", "$1,294.59"),
    # Chicago gold: 460 x 1.320 x 1.05 x 1.06 = 675.81; each child 460 x .765 x 1.05 x 1.06 = 391.66, three of four charged
    ("four children, three charged", H + "a,enrolled,40,60601,,10;8;6;4\nb,enrolled,40,60601,,", "gold", "$2,526.60"),
]

# (name, census, should the quote be held)
HOLDS = [
    ("clean census", data.SAMPLES["bakery"]["census"], False),
    ("missing age", H + "a,enrolled,,78701,,\nb,enrolled,30,78701,,\nc,enrolled,30,78701,,", True),
    ("unrated ZIP", H + "a,enrolled,30,94110,,\nb,enrolled,30,78701,,\nc,enrolled,30,78701,,", True),
    ("adult child", H + "a,enrolled,55,78701,,27\nb,enrolled,30,78701,,", True),
    ("low participation", data.SAMPLES["low"]["census"], True),
    ("one employee", H + "a,enrolled,30,78701,,", True),
]


def note_cases() -> list[tuple[str, str, bool]]:
    ok = "Thanks for the context. We put together the Silver PPO with your client's concern about staff costs in mind."
    return [
        ("faithful opening", ok, True),
        ("offline template", note.template(engine.quote(data.SAMPLES["bakery"]["census"])), True),
        ("invented premium", ok + " It comes to $4,100.00 a month.", False),
        ("real figure, wrong label", ok + " The employer pays $9,789.16.", False),
        ("invented discount", ok + " That saves them 12 percent.", False),
        ("amount in words", ok + " It is about nine thousand a month.", False),
        ("wrong plan", ok.replace("Silver PPO", "Gold PPO"), False),
        ("promise", ok + " This rate is guaranteed.", False),
        ("coverage claim", ok + " Their current doctors will be covered.", False),
        ("outside link", ok + " Sign at www.example.com today.", False),
    ]


def evaluate() -> dict:
    pricing = []
    for name, text, plan, want in PRICING:
        q = engine.quote(text, 70, plan)
        got = next((p["monthly"] for p in q["plans"] if p["key"] == plan), None)
        pricing.append({"case": name, "expected": want, "got": got, "ok": got == want})
    holds = []
    for name, text, want in HOLDS:
        got = engine.quote(text)["status"] == "held"
        holds.append({"case": name, "expected": "held" if want else "ready", "got": "held" if got else "ready", "ok": got == want})
    q = engine.quote(data.SAMPLES["bakery"]["census"])
    notes = []
    for name, text, good in note_cases():
        passed = not note.check(text, q)
        notes.append({"case": name, "expected": "send" if good else "reject", "got": "send" if passed else "reject", "ok": passed == good})
    sets = {"Premiums": pricing, "Census holds": holds, "Draft checks": notes}
    return {"sets": [{"name": k, "correct": sum(r["ok"] for r in v), "total": len(v), "rows": v} for k, v in sets.items()],
            "passed": all(r["ok"] for v in sets.values() for r in v)}


if __name__ == "__main__":
    result = evaluate()
    for s in result["sets"]:
        print(f"{s['name']}: {s['correct']}/{s['total']}")
        for r in s["rows"]:
            if not r["ok"]:
                print(f"  FAIL {r['case']}: expected {r['expected']}, got {r['got']}")
    raise SystemExit(0 if result["passed"] else 1)
