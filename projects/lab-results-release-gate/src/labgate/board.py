"""Turns one run of the graph into the words and numbers on the page."""

from __future__ import annotations

from datetime import date

from . import files, generator, pipeline, rules

# The example's clock: the delivery arrives at 7, the reader looks at 8, the last one was accepted a day earlier.
TODAY = date(2027, 3, 2)
AGE_FRESH, AGE_WAITING = 1, 25
WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six"]


def _day(value: date) -> str:
    return f"{value:%a} {value.day} {value:%b}"


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _why(found: list[rules.Finding]) -> str:
    """One reason if the tests share it, otherwise each is explained below."""
    reasons = {(f.reason, f.sentence.split(": ", 1)[1]) for f in found}
    if len(reasons) == 1:
        return reasons.pop()[1].rstrip(".")
    return "for different reasons, each shown below"


def headline(findings: dict[str, rules.Finding]) -> str:
    stopped = [f for f in findings.values() if f.verdict == "stop"]
    person = [f for f in findings.values() if f.verdict == "person"]
    if not stopped and not person:
        return "All six tests can be used."
    if stopped and person:
        return (f"{WORDS[len(stopped)]} of six tests stopped and {WORDS[len(person)].lower()} "
                f"{'needs' if len(person) == 1 else 'need'} a person to look.")
    found, verb = (stopped, "stopped") if stopped else (person, "need a person to look")
    if len(found) == 1 and not stopped:
        verb = "needs a person to look"
    return f"{WORDS[len(found)]} of six tests {verb}: {_why(found)}."


def _notes(findings: dict[str, rules.Finding]) -> list[str]:
    contracts = files.contracts()
    notes = []
    converted = [contracts[t].name for t, f in findings.items() if f.converted and f.verdict == "use"]
    if converted:
        notes.append(f"{_join(converted)}: sent in micromolar and labelled so. Converted as the label says.")
    stronger = [contracts[t].name for t, f in findings.items() if f.new_series and f.verdict == "use"]
    if stronger:
        notes.append(f"{_join(stronger)}: the new compounds look about a thousand times stronger. The control "
                     "compound and the compounds measured before did not move, so this is chemistry, not a unit.")
    return notes


def _proof(test: str, found: rules.Finding) -> dict:
    contract = files.contracts()[test]
    dots = {"runs": found.control_runs, "mean": found.control_mean, "allowed": found.allowed,
            "has_today": found.control_today is not None, "today": found.control_today or 0.0}
    return {
        "test": test,
        "name": contract.name,
        "purpose": contract.purpose,
        "verdict": "Stopped" if found.verdict == "stop" else "A person must look",
        "sentence": found.sentence.split(": ", 1)[1],
        "factor": f"Likely factor: {found.factor:,}. Nothing was changed in the file." if found.factor else "",
        "question": found.question,
        "checks": [{"name": contract.checks[k], "passed": ok, "detail": detail}
                   for k, (ok, detail) in found.checks.items()],
        "dots": dots,
    }


def _product(spec: files.Product, run: pipeline.Run, bad: dict[str, rules.Finding]) -> dict:
    mine = pipeline.upstream_tests(spec.id)
    waits = spec.id in run.waiting
    contracts = files.contracts()
    wait = max((contracts[t].answer_days for t in bad if t in mine), default=0)
    if waits and not wait:  # held only because the whole delivery is held
        wait = max(contracts[t].answer_days for t in bad)
    after = pipeline.move(spec.roadmap_date, spec.days_to_spare, wait if waits else 0)
    passed, total = run.checks_run[spec.id]
    age = AGE_WAITING if waits else AGE_FRESH
    return {
        "id": spec.id,
        "name": spec.name,
        "owner": spec.owner,
        "people": spec.people,
        "age_hours": age,
        "promised_hours": spec.max_age_hours,
        "late": age > spec.max_age_hours,
        "checks": f"{passed} of {total}",
        "item": spec.roadmap_item,
        "before": _day(spec.roadmap_date),
        "after": _day(after),
        "moved": after != spec.roadmap_date,
        "spare": spec.days_to_spare,
    }


def _message(findings, bad, waiting: list[dict], warned: list[dict], answer: str) -> list[str]:
    contracts = files.contracts()
    if not bad:
        return [
            f"Delivery of {_day(TODAY)}: nothing stopped.",
            "Why: all six tests passed their checks.",
            "Waiting: no data product.",
            "Until: not needed, no roadmap date moves.",
            "Asked: nothing to ask the laboratory.",
        ]
    names = _join([contracts[t].name for t in bad])
    why = "; ".join(f"{contracts[t].name}: {f.sentence.split(': ', 1)[1].rstrip('.')}" for t, f in bad.items())
    if warned:
        first = f"Delivery of {_day(TODAY)}: nothing held. Passed on with a warning for {names}."
        third = f"Carrying the warning: {_join([p['name'] for p in warned])}."
        fourth = "Until: treat these results as unconfirmed. No roadmap date moves."
    else:
        first = f"Delivery of {_day(TODAY)}: held for {names}." if len(waiting) < 8 else \
            f"Delivery of {_day(TODAY)}: the whole delivery is held because of {names}."
        third = f"Waiting: {_join([p['name'] for p in waiting])}."
        moved = [f"{p['name']} {p['before']} to {p['after']}" for p in waiting if p["moved"]]
        fourth = f"Until: the laboratory answers, assumed by {answer}. " + \
            (f"Dates that move: {'; '.join(moved)}." if moved else "No roadmap date moves.")
    return [first, f"Why: {why}.", third, fourth,
            "Asked: the outside laboratory. The question is drafted here and has not been sent."]


def check(key: str, policy: str, limits: rules.Limits) -> dict:
    run = pipeline.run(generator.prepared(key), policy, limits)
    contracts, products = files.contracts(), files.products()
    bad = {t: f for t, f in run.findings.items() if f.verdict != "use"}
    rows = [_product(p, run, bad) for p in products.values()]
    waiting = [p for p in rows if p["id"] in run.waiting]
    warned = [p for p in rows if p["id"] in run.warned]
    fresh = [p["name"] for p in rows if p["id"] not in run.waiting | run.warned]
    days = max((contracts[t].answer_days for t in bad), default=0)
    answer = _day(pipeline.move(TODAY, 0, days))
    held = [t for t in contracts if t not in run.loaded]
    if not bad:
        action = "Nothing is held."
    elif policy == "warn":
        action = "Nothing is held. The results go on with a warning."
    elif policy == "whole":
        action = "The whole delivery is held."
    else:
        action = f"{WORDS[len(held)]} {'test is' if len(held) == 1 else 'tests are'} held. The others go on."
    return {
        "date": _day(TODAY),
        "headline": headline(run.findings),
        "action": action,
        "state": "stop" if any(f.verdict == "stop" for f in bad.values()) else "person" if bad else "use",
        "notes": _notes(run.findings),
        "stopped": [_proof(t, f) for t, f in bad.items()],
        "waiting": waiting,
        "warned": warned,
        "fresh": fresh,
        "assumption": f"Assumed: the laboratory answers in {days} working days, by {answer}." if bad else "",
        "message": _message(run.findings, bad, waiting, warned, answer),
        "built": len(run.loaded),
    }
