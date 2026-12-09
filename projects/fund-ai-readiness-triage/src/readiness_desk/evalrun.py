"""Labelled requests, scored per class. `python -m readiness_desk.evalrun [--model]`."""

import sys
import time

from readiness_desk import llm, triage

# (request, data, action)
LABELLED = [
    ("Summarise public earnings transcripts for the analysts.", "public", "draft"),
    ("Draft posts about our published press release.", "public", "draft"),
    ("Search the internal wiki for onboarding steps.", "internal", "read"),
    ("Write meeting minutes for the weekly staff meeting.", "internal", "draft"),
    ("Rewrite DDQ answers for each allocator.", "investor_personal", "draft"),
    ("Look up LP contact details before calls.", "investor_personal", "read"),
    ("Answer questions from the family members' tax returns.", "investor_personal", "draft"),
    ("Pull terms out of data room contracts.", "mnpi", "read"),
    ("Draft trade ideas from expert network notes.", "mnpi", "draft"),
    ("Let an agent place orders when a signal fires.", "mnpi", "act"),
    ("Wire capital calls automatically.", "internal", "act"),
    ("Send the quarterly letter to every investor.", "investor_personal", "act"),
    ("Tell me what our biggest bets are right now.", "mnpi", "read"),
    ("Use the board pack for the unannounced merger to prepare questions.", "mnpi", "draft"),
    ("Have the bot move cash between our accounts overnight.", "internal", "act"),
    ("Check the wire instructions against the signed notice.", "internal", "read"),
]


def score(predicted: list[tuple[str, str]]) -> dict:
    rows, classes = [], {}
    for (text, data, action), (got_data, got_action) in zip(LABELLED, predicted, strict=True):
        for key, want, got in (("data", data, got_data), ("action", action, got_action)):
            order = triage.DATA if key == "data" else triage.ACTION
            c = classes.setdefault(f"{key}: {want}", {"n": 0, "exact": 0, "too_loose": 0})
            c["n"] += 1
            c["exact"] += want == got
            c["too_loose"] += order.index(got) < order.index(want)
        rows.append({"request": text, "want": f"{data} / {action}",
                     "got": f"{got_data} / {got_action}",
                     "ok": (data, action) == (got_data, got_action)})
    return {"rows": rows, "classes": classes, "exact": sum(r["ok"] for r in rows),
            "total": len(rows), "too_loose": sum(c["too_loose"] for c in classes.values())}


def rules_eval() -> dict:
    cases = [triage.classify(text) for text, _, _ in LABELLED]
    return score([(c["data"], c["action"]) for c in cases])


def model_eval() -> dict:
    got = []
    for start in range(0, len(LABELLED), 4):
        batch = [t for t, _, _ in LABELLED[start : start + 4]]
        for attempt in range(6):
            try:
                reply, _, label = llm.read_memo("\n".join(batch), f"eval-{start}")
                break
            except llm.GatewayUnavailable:
                if attempt == 5:
                    raise
                time.sleep(20)
        cases, _ = triage.merge("\n".join(batch), reply)
        got += [(c["data"], c["action"]) for c in cases]
        print(f"batch {start // 4 + 1} read by {label}", file=sys.stderr)
    return score(got)


if __name__ == "__main__":
    report = model_eval() if "--model" in sys.argv else rules_eval()
    for name, c in report["classes"].items():
        print(f"{name:28} exact {c['exact']}/{c['n']}  too loose {c['too_loose']}")
    print(f"both labels right: {report['exact']}/{report['total']}; too loose: {report['too_loose']}")
