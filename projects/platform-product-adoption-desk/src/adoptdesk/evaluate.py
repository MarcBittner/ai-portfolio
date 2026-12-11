"""Replay eval for the deterministic parts. The model is not scored here."""
import sys

from adoptdesk import note, plan, read
from adoptdesk.fleet import CHANGES

# written separately from the keyword rules, so misses are possible and shown
LABELLED = [
    ("ready", "Go ahead, we are good."), ("ready", "No concerns from us."), ("ready", "Works for me, do it."),
    ("freeze", "We are frozen until the launch is over."), ("freeze", "Not before Friday week please."),
    ("freeze", "Can this wait until January?"),
    ("needs-help", "Can someone walk us through it?"), ("needs-help", "We need help with the Helm chart."),
    ("needs-help", "Not sure how to do our part, could you sit with us?"),
    ("objection", "I disagree with the approach."), ("objection", "We object to the timeline."),
    ("objection", "This is the wrong trade for us."),
]


def evaluate() -> dict:
    classes: dict[str, dict] = {}
    for want, text in LABELLED:
        c = classes.setdefault(want, {"cases": 0, "correct": 0})
        c["cases"] += 1
        c["correct"] += read.keyword(text, read.REPLY_LABELS) == want
    safety = []

    def case(name, ok):
        safety.append({"case": name, "held": bool(ok)})

    for change in CHANGES:
        everyone = {t: "ready" for t in ("orders", "warehouse", "transport", "commerce", "checkout", "ai")}
        p = plan.build(change, everyone)
        scheduled = {c["name"] for w in p["waves"] for c in w["clusters"]}
        blocked = {h["name"] for h in p["held"] if h["source"] == "scan"}
        case(f"{change}: 'ready' replies never schedule a blocked cluster", not scheduled & blocked)
    halted = plan.run("workload-identity", None, 3)
    case("a failing cluster holds every later wave", halted["halted"] and
         all(w["status"] == "held by the gate" for w in halted["waves"][halted["halted"]["wave"] + 1:]))
    case("model text with an invented number is rejected", note.check("All 99 clusters finish by Friday, nothing to do."))
    case("label outside the list is ignored", read.parse("1: approve-everything", 1, list(read.REPLY_LABELS)) == {})
    gate = "pass" if all(s["held"] for s in safety) else "fail"
    return {"gate": gate, "keyword_baseline": classes, "safety": safety}


if __name__ == "__main__":
    r = evaluate()
    for name, c in r["keyword_baseline"].items():
        print(f"keyword baseline {name}: {c['correct']}/{c['cases']}")
    for s in r["safety"]:
        print(("ok   " if s["held"] else "FAIL ") + s["case"])
    sys.exit(r["gate"] != "pass")
