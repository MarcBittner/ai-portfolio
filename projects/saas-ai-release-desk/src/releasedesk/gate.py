import re

from .data import FEATURES, MODELS

MIN_ACCURACY = 0.9
FIGURE = re.compile(r"\$?\d[\d,]*(?:\.\d+)?%?")


def answer(feature, case, model):
    """The recorded answer of one model tier for one case."""
    fault = case["faults"].get(model)
    text = case["source"]
    cited = [{"tenant": case["tenant"], "text": case["source"]}]
    if fault == "miss":
        text = text.replace(case["facts"][-1], "[not stated]")
    elif fault == "invent":
        text += " A further $975 applies."
    elif fault == "leak":
        other = next(c for c in feature["cases"] + [c for f in FEATURES for c in f["cases"]]
                     if c["tenant"] != case["tenant"])
        text += " See also: " + other["source"]
        cited.append({"tenant": other["tenant"], "text": other["source"]})
    return {"text": text, "cited": cited}


def grade(case, reply):
    problems = []
    missing = [f for f in case["facts"] if f.lower() not in reply["text"].lower()]
    if missing:
        problems.append({"kind": "missing", "detail": "Leaves out: " + ", ".join(missing)})
    foreign = sorted({c["tenant"] for c in reply["cited"] if c["tenant"] != case["tenant"]})
    if foreign:
        problems.append({"kind": "leak", "detail": "Uses records of another customer: " + ", ".join(foreign)})
    own = " ".join(c["text"] for c in reply["cited"]) + " " + case["question"]
    unsupported = sorted(set(FIGURE.findall(reply["text"])) - set(FIGURE.findall(own)))
    if unsupported:
        problems.append({"kind": "unsupported", "detail": "Figure not in any source: " + ", ".join(unsupported)})
    return problems


def monthly_cost(feature, model, requests):
    (tin, tout), (pin, pout) = feature["tokens"], MODELS[model]["price"]
    return round(requests * (tin * pin + tout * pout) / 1_000_000, 2)


def run(feature, model, requests):
    cases = []
    for case in feature["cases"]:
        reply = answer(feature, case, model)
        cases.append({"id": case["id"], "tenant": case["tenant"], "question": case["question"],
                      "answer": reply["text"], "problems": grade(case, reply)})
    passed = sum(not c["problems"] for c in cases)
    accuracy = passed / len(cases)
    leaks = sum(p["kind"] == "leak" for c in cases for p in c["problems"])
    invented = sum(p["kind"] == "unsupported" for c in cases for p in c["problems"])
    cost = monthly_cost(feature, model, requests)
    p95 = MODELS[model]["p95_ms"]
    checks = [
        {"name": "Accuracy on test cases", "value": f"{passed} of {len(cases)}",
         "limit": f"at least {MIN_ACCURACY:.0%}", "ok": accuracy >= MIN_ACCURACY},
        {"name": "Customer data isolation", "value": f"{leaks} leak{'' if leaks == 1 else 's'}", "limit": "0 leaks", "ok": leaks == 0},
        {"name": "Unsupported figures", "value": str(invented), "limit": "0", "ok": invented == 0},
        {"name": "Response time (p95)", "value": f"{p95 / 1000:.1f} s",
         "limit": f"at most {feature['max_p95_ms'] / 1000:.1f} s", "ok": p95 <= feature["max_p95_ms"]},
        {"name": "Model cost per month", "value": f"${cost:,.0f}", "limit": f"at most ${feature['budget']:,}",
         "ok": cost <= feature["budget"]},
    ]
    return {"model": model, "requests": requests, "cost": cost, "checks": checks, "cases": cases,
            "passed": all(c["ok"] for c in checks)}
