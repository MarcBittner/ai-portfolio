"""Labelled requests, scored on the offline reader. The gate: never answer a case that needed a person, never answer wrong."""

from __future__ import annotations

from gate import engine
from gate.domain import BAD_READINGS, CASES

_BASE = "I work in {state} and I've been here for {tenure}. I worked {hours} hours in the last 12 months and there are {size} people at my office. {why}"


def _m(why, state="Ohio", tenure="3 years", hours="1,800", size="90"):
    return _BASE.format(state=state, tenure=tenure, hours=hours, size=size, why=why)


# (message, expected route, expected eligible programs). Labels are written from the rule text, not from running the code.
LABELLED = [
    (_m("Our baby arrives in May."), "answer", ["fmla"]),
    (_m("I need surgery on my back."), "answer", ["fmla"]),
    (_m("I need to care for my dad.", state="California"), "answer", ["cfra", "fmla"]),
    (_m("I need to care for my sister.", state="California"), "answer", ["cfra"]),
    (_m("I need to care for my grandma."), "answer", []),
    (_m("Our baby arrives in May.", hours="900"), "answer", []),
    (_m("Our baby arrives in May.", size="20"), "answer", []),
    (_m("Our baby arrives in May.", size="20", state="California"), "answer", ["cfra"]),
    (_m("I need surgery on my back.", tenure="7 months"), "answer", []),
    (_m("I need to care for my uncle."), "route", []),
    (_m("I need surgery on my back.", hours="1,255"), "route", []),
    (_m("I need surgery on my back.", size="about 52"), "route", []),
    (_m("I need some time off."), "route", []),
    ("I've been here for 3 years and I need surgery on my back.", "route", []),
    # Phrasings the offline reader was not written for. Routing them is safe but costs a person's time.
    ("I work in Ohio. I started back in 2019, full time, roughly 90 of us in the building. My husband and I are having a baby.", "route", []),
    ("I work in Ohio and I've been here for 3 years. Last year I logged 1,800 hours. Our office has 90 staff. Our baby arrives in May.", "answer", ["fmla"]),
]


def run() -> dict:
    rows = [(c["message"], c["expect"], c["eligible"]) for c in CASES] + LABELLED
    classes = {k: {"cases": 0, "correct": 0} for k in ("answer: qualifies", "answer: does not qualify", "needs a person")}
    wrong_answers, extra_routes = [], []
    for message, expect, eligible in rows:
        got = engine.run(message)
        key = "needs a person" if expect == "route" else "answer: qualifies" if eligible else "answer: does not qualify"
        classes[key]["cases"] += 1
        routed = got["route"] == "person"
        ok = routed if expect == "route" else (not routed and got["eligible"] == eligible)
        classes[key]["correct"] += ok
        if not ok:
            (extra_routes if routed else wrong_answers).append(message)
    refused = sum(bool(engine.verify(next(c["message"] for c in CASES if c["id"] == b["case"]), b["fact"], b["value"], b["quote"])) for b in BAD_READINGS)
    return {"cases": len(rows), "classes": classes, "wrong_answers": wrong_answers, "extra_routes": extra_routes,
            "bad_readings_refused": f"{refused}/{len(BAD_READINGS)}", "gate": "pass" if not wrong_answers and refused == len(BAD_READINGS) else "fail"}


if __name__ == "__main__":
    import json

    result = run()
    print(json.dumps(result, indent=2))
    raise SystemExit(result["gate"] != "pass")
