"""One visitor's copy of the practice: the shared records plus the answers this visitor gave."""

import copy
from datetime import date

from . import fhir, pairs, rules, sample, story, warehouse

CHARTS = sample.practice()
CHOICES = {
    "practice": "the practice's record is right",
    "outside": "the outside record is right",
    "unknown": "cannot be told, measure again",
}
NURSE_REF = f"Practitioner/{sample.NURSE['id']}"
MOST_CHANGES = 30


class Refused(Exception):
    """The change does not fit the state of the question."""


def question(patient: str) -> story.Occasion | None:
    """The held reading of the shared records that a nurse is asked about."""
    found = story.occasions(story.records_of(CHARTS[patient].resources))
    return next((o for o in found if o.held), None)


def _recorded(step: int) -> str:
    return f"{sample.TODAY.isoformat()}T08:{min(step, 59):02d}:00-05:00"


def _task(patient: str, asked: story.Occasion, status: str, note: str = "") -> dict:
    target = next(r for r in asked.records if r.source == "outside")
    task = {
        "resourceType": "Task",
        "id": f"{patient}-question",
        "status": status,
        "intent": "order",
        "description": "Two records give different numbers for one blood pressure reading. Which is right?",
        "focus": {"reference": f"Observation/{target.number}"},
        "for": {"reference": f"Patient/{patient}"},
        "owner": {"reference": NURSE_REF, "display": story.NURSE},
    }
    if note:
        task["note"] = [{"text": note}]
    return fhir.check(task)


def apply(patient: str, choices: list[str]) -> tuple[list[dict], dict | None, list[str]]:
    """Replays the visitor's answers. Writes new versions; nothing is ever removed or changed in place."""
    resources = copy.deepcopy(CHARTS[patient].resources)
    asked = question(patient)
    if asked is None:
        return resources, None, []
    latest = {o["id"]: o for o in resources if o["resourceType"] == "Observation"}
    task = _task(patient, asked, "requested")
    log: list[str] = []
    withdrawn: list[str] = []

    def write(ident: str, status: str, step: int, why: str) -> None:
        previous = latest[ident]
        version = int(previous["meta"]["versionId"]) + 1
        new = copy.deepcopy(previous)
        new["status"] = status
        new["meta"]["versionId"] = str(version)
        resources.append(fhir.check(new))
        latest[ident] = new
        resources.append(fhir.check({
            "resourceType": "Provenance",
            "id": f"{ident}-v{version}",
            "target": [{"reference": f"Observation/{ident}/_history/{version}"}],
            "recorded": _recorded(step),
            "reason": [{"text": why}],
            "agent": [{"who": {"reference": NURSE_REF, "display": story.NURSE}}],
            "entity": [{"role": "revision", "what": {"reference": f"Observation/{ident}/_history/{version - 1}"}}],
        }))  # fmt: skip
        whose = {"practice": "our visit record", "outside": "the outside record"}[fhir.source_of(new)]
        log.append(
            f"8:{min(step, 59):02d} {story.NURSE}: version {version} of {whose} is "
            f"'{status.replace('-', ' ')}'. {why}. Version {version - 1} is kept."
        )

    for step, choice in enumerate(choices, start=1):
        if choice == "undo":
            why = "Answer taken back, the question is open again"
            for ident in withdrawn:
                write(ident, "final", step, why)
            if not withdrawn:
                log.append(f"8:{min(step, 59):02d} {story.NURSE}: {why.lower()}.")
            withdrawn = []
            task = _task(patient, asked, "requested")
            continue
        why = f"Nurse's answer: {CHOICES[choice]}"
        if choice == "unknown":
            task = _task(patient, asked, "in-progress", "Measure again")
            log.append(f"8:{min(step, 59):02d} {story.NURSE}: {CHOICES[choice]}. No value is given to anybody.")
            continue
        wrong = "outside" if choice == "practice" else "practice"
        withdrawn = [r.number for r in asked.records if r.source == wrong]
        for ident in withdrawn:
            write(ident, "entered-in-error", step, why)
        task = _task(patient, asked, "completed")
    resources.append(task)
    return resources, task, log


def answered(choices: list[str]) -> str | None:
    return choices[-1] if choices and choices[-1] != "undo" else None


def change(patient: str, choices: list[str], choice: str) -> list[str]:
    if question(patient) is None:
        raise Refused("This patient has no open question.")
    if choice == "undo" and not answered(choices):
        raise Refused("There is no answer to take back.")
    if choice != "undo" and answered(choices):
        raise Refused("This question is already answered. Press Undo first.")
    if len(choices) >= MOST_CHANGES:
        raise Refused("That is enough changes for one patient. Press Reset sample data.")
    return [*choices, choice]


def _rows(patient: str, chart: sample.Chart, resources: list[dict]) -> dict[str, list[tuple]]:
    rows: dict[str, list[tuple]] = {name: [] for name in warehouse.TABLES}
    born = chart.patient["birthDate"]
    has = any(r["resourceType"] == "Condition" for r in chart.resources)
    rows["raw_patients"].append((patient, date.fromisoformat(born), has))
    records = story.records_of(resources)
    for r in records:
        rows[f"raw_{r.source}"].append(
            (patient, r.number, r.version, r.status, rules.day(r), r.setting, r.systolic, r.diastolic, r.unit)
        )
    for o in story.occasions(records):
        for r in o.records:
            used = o.held or r == o.kept
            rows["raw_occasion"].append((patient, r.source, r.number, r.version, used, o.held))
    return rows


_BASE = {p: _rows(p, c, c.resources) for p, c in CHARTS.items()}


def _questions_a_year() -> int:
    year = sample.TODAY.year
    return sum(
        o.held and rules.day(o.first).year == year
        for c in CHARTS.values()
        for o in story.occasions(story.records_of(c.resources))
    )


QUESTIONS_THIS_YEAR = _questions_a_year()


def build(visitor: dict[str, list[str]]) -> dict:
    """Runs dbt over the whole practice with this visitor's answers."""
    applied = {p: apply(p, choices) for p, choices in visitor.items() if choices}
    rows: dict[str, list[tuple]] = {name: [] for name in warehouse.TABLES}
    for patient, base in _BASE.items():
        mine = _rows(patient, CHARTS[patient], applied[patient][0]) if patient in applied else base
        for name in rows:
            rows[name] += mine[name]
    out = warehouse.run(rows)
    results = [row["result"] for row in out["control"].values()]
    out["quality"] = {
        "patients": len(results),
        "controlled": results.count("controlled"),
        "waits": results.count("waits"),
    }
    return out


def quality_line(q: dict) -> str:
    low, waits, total = q["controlled"], q["waits"], q["patients"]
    if not waits:
        return f"Blood pressure under control: {low} of {total} patients, none waits for an answer"
    verb = "waits" if waits == 1 else "wait"
    between = f"{low} or {low + waits}" if waits == 1 else f"{low} to {low + waits}"
    return f"Blood pressure under control: {between} of {total} patients, {waits} {verb} for an answer"


def _may_count(row: dict | None) -> str:
    if row is None:
        return "This patient is not part of the number."
    return {
        "waits": "Not yet. This patient waits: neither under control nor not.",
        "controlled": "Yes, as under control.",
        "not_controlled": "Yes, as not under control.",
    }[row["result"]]


def _age(born: str) -> int:
    b, t = date.fromisoformat(born), sample.TODAY
    return t.year - b.year - ((t.month, t.day) < (b.month, b.day))


def patients() -> list[dict]:
    chosen = (CHARTS[p].patient for p in sample.CHOOSABLE)
    return [{"id": c["id"], "name": c["name"][0]["text"], "age": _age(c["birthDate"])} for c in chosen]


def view(patient: str, visitor: dict[str, list[str]]) -> dict:
    choices = visitor.get(patient, [])
    resources, task, log = apply(patient, choices)
    found = story.occasions(story.records_of(resources))
    choice = answered(choices)
    lines = story.timeline(resources, found, choice)
    out = build(visitor)
    asked = question(patient)
    info = next(p for p in patients() if p["id"] == patient)
    ask = None
    if asked:
        ask = {
            "about": f"The reading of {story.long_day(asked.first)}",
            "records": [f"{story.source_name(r)}: {story.number(r)} mm Hg" for r in asked.records],
            "answered": choice,
            "answer": CHOICES.get(choice or "", ""),
            "status": {"requested": "open", "in-progress": "measure again", "completed": "answered"}[task["status"]],
        }
    moved = ""
    if choice in ("practice", "outside"):
        if out["control"][patient]["day"] == rules.day(question(patient).first):
            moved = "One answer, three places changed, none by hand: the timeline, the doctor's view, the quality number."
        else:
            moved = (
                "One answer, two places changed, none by hand: the timeline and the doctor's view. "
                "The quality number does not move, because a later reading is the one that counts."
            )
    elif choice == "unknown":
        moved = "One answer recorded. No value is given to anybody; the number stays a range until a new reading."
    return {
        "patient": info,
        "headline": story.headline(lines),
        "lines": lines,
        "doctor": story.doctor_view(found),
        "quality": quality_line(out["quality"]),
        "may_count": _may_count(out["control"].get(patient)),
        "ask": ask,
        "moved": moved,
        "log": log,
        "sql": out["sql"],
        "tests": out["tests"],
    }


def report_csv(visitor: dict[str, list[str]]) -> str:
    """The file for the health plan: counts only, from the same model as the page."""
    q = build(visitor)["quality"]
    return (
        "measure,year,as_of,patients,controlled_at_least,controlled_at_most,waiting_for_an_answer\n"
        f"blood pressure under control,{sample.TODAY.year},{sample.TODAY.isoformat()},{q['patients']},"
        f"{q['controlled']},{q['controlled'] + q['waits']},{q['waits']}\n"
    )


def count() -> dict:
    """How often the rules are wrong, on the 100 pairs that did not set their limits."""
    made = pairs.generate()[pairs.SETTING_PAIRS :]
    score = rules.evaluate([p for _, p in made])
    wrong = []
    for _, p in made:
        got = rules.decide(p.first, p.second).answer
        if got != p.truth:
            wrong.append(f"{p.made}: it is '{p.truth}', the rules say '{got}'")
    return {
        "slipped": score.slipped,
        "disagreements": score.disagreements,
        "asked_needlessly": score.asked_needlessly,
        "harmless": score.harmless,
        "wrong_otherwise": score.wrong_otherwise,
        "wrong": sorted(wrong),
        "gap_minutes": rules.GAP_MINUTES,
        "rounding": rules.ROUNDING_MMHG,
        "total": len(pairs.generate()),
        "questions_this_year": QUESTIONS_THIS_YEAR,
        "patients": len(CHARTS),
        "setting": pairs.SETTING_PAIRS,
    }
