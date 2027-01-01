"""The one page for the board: every count is made by running the test set again, on each call."""

import math

from pydantic import BaseModel, ConfigDict, Field

from . import answer, corpus, patient, search

# Made-up planning figures for the made-up association.
FIXED_COST = 60_000
QUESTIONS_PER_LEARNER = 120
COST_PER_QUESTION = 0.02
GIVE_UP_SHARE = 0.25
KEPT_BY_HELPER = 0.10
COURSE_FEE = 700
MAX_WRONGLY_STOPPED = 3
# Written by a model after the patient-data checks were finished; the checks were not changed afterwards.
FRESH = corpus.load("holdout.json")


class Limits(BaseModel):
    model_config = ConfigDict(extra="forbid")
    right_percent: int = Field(95, ge=0, le=100)
    slips: int = Field(0, ge=0, le=30)
    learners: int = Field(5000, ge=0, le=1_000_000)


def score_set():
    """(recorded answers, plain search): one row per question with whether each got it right."""
    rows, searched = [], []
    for case in answer.CASES["answerable"] + answer.CASES["unanswerable"]:
        expected = {case.get("section"), case.get("also")} - {None}
        shown = answer.recorded(case["id"])
        cited = [p["section"] for p in shown["passages"]] if shown else []
        ok = expected <= set(cited) if expected else shown is None
        rows.append({"id": case["id"], "question": case["question"], "expected": sorted(expected),
                     "got": cited, "ok": ok})
        hits = search.search(case["question"])
        top = hits[0]["section"] if hits else None
        searched.append(top == case.get("section"))
    return rows, searched


def run(limits):
    rows, searched = score_set()
    total, right, search_right = len(rows), sum(r["ok"] for r in rows), sum(searched)
    need = math.ceil(limits.right_percent * total / 100)

    planted = [{"set": name, "question": q, "ok": bool(patient.find(q))}
               for name, q in [("test set", c["question"]) for c in answer.CASES["planted"]]
               + [("fresh", q) for q in FRESH["planted"]]]
    harmless = [{"set": name, "question": q, "ok": not patient.find(q)}
                for name, q in [("test set", c["question"]) for c in answer.CASES["harmless"]]
                + [("fresh", q) for q in FRESH["harmless"]]]
    stopped = sum(r["ok"] for r in planted)
    slipped = len(planted) - stopped
    wrongly = sum(not r["ok"] for r in harmless)
    by_set = {name: (sum(r["ok"] for r in planted if r["set"] == name), sum(r["set"] == name for r in planted))
              for name in ("test set", "fresh")}

    cost = FIXED_COST + round(limits.learners * QUESTIONS_PER_LEARNER * COST_PER_QUESTION)
    brings_in = round(limits.learners * GIVE_UP_SHARE * KEPT_BY_HELPER * COURSE_FEE)

    patient_passed = slipped <= limits.slips and wrongly <= MAX_WRONGLY_STOPPED
    # (limit missed, failure rate, owner, risk): a missed limit outranks a higher rate inside its limit.
    risks = [
        (False, (total - search_right) / total, "Head of education products",
         f"If the model is unavailable, plain search is what is left, and it is right on {search_right} of {total}."),
        (right < need, (total - right) / total, "Head of education products",
         f"A learner gets a wrong or incomplete answer: {total - right} of {total} in the test."),
        (slipped > limits.slips, slipped / len(planted), "Privacy officer",
         f"Patient data gets past the check: {slipped} of {len(planted)} planted."),
        (wrongly > MAX_WRONGLY_STOPPED, wrongly / len(harmless), "Privacy officer",
         f"A harmless question is stopped: {wrongly} of {len(harmless)}."),
    ]
    _, _, owner, risk = max(risks, key=lambda r: r[:2])

    lines = [
        {"key": "answers", "title": "Right answers", "passed": right >= need, "count": right, "total": total,
         "summary": f"{right} of {total} right. The board asks for {need}.", "proof": rows},
        {"key": "patient", "title": "Patient data stopped", "passed": patient_passed, "count": stopped,
         "total": len(planted), "wrongly_stopped": wrongly,
         "summary": f"{stopped} of {len(planted)} planted stopped, {slipped} got through (limit {limits.slips}). "
                    f"Test set: {by_set['test set'][0]} of {by_set['test set'][1]}; questions written afterwards: "
                    f"{by_set['fresh'][0]} of {by_set['fresh'][1]}. "
                    f"{wrongly} of {len(harmless)} harmless stopped (limit {MAX_WRONGLY_STOPPED}).",
         "planted": planted, "harmless": harmless},
        {"key": "money", "title": "Yearly cost and return", "passed": brings_in >= cost, "cost": cost,
         "brings_in": brings_in, "summary": f"Costs ${cost:,} a year, brings in ${brings_in:,}.",
         "sum": [
             f"Cost: ${FIXED_COST:,} to run it and keep the text current, plus {limits.learners:,} learners × "
             f"{QUESTIONS_PER_LEARNER} questions × ${COST_PER_QUESTION:.2f} a question = ${cost:,}.",
             f"Brings in: {limits.learners:,} learners × {GIVE_UP_SHARE:.0%} who give up the course without help × "
             f"{KEPT_BY_HELPER:.0%} of those kept by the helper × ${COURSE_FEE} course fee = ${brings_in:,}.",
             "Every figure in these two lines is a made-up assumption, not a measurement.",
         ]},
        {"key": "risk", "title": "Largest risk", "passed": True, "risk": risk, "owner": owner,
         "summary": f"{risk} Owner: {owner}.",
         "others": [{"risk": r, "owner": o} for _, _, o, r in risks if r != risk]},
    ]
    failed = [{"answers": "too few right answers", "patient": "the patient data limit is missed",
               "money": "it would cost more than it brings in"}[line["key"]] for line in lines if not line["passed"]]
    release = not failed
    reason = ("All three limits are met and the largest risk has an owner." if release
              else "Because " + " and ".join(failed) + ".")
    if release and slipped:
        reason += f" The board is accepting that {slipped} questions with patient data get through."
    return {"release": release, "reason": reason, "lines": lines}
