"""The rules of release. Each one can refuse a build on its own."""

# Out of 30 questions.
FLOORS = {"search": 27, "grounding": 29, "answer": 27}
MAX_WORSE = 1


def passed(result):
    return bool(result) and not result["failed"] and all(result[step] for step in FLOORS)


def scores(results):
    return {step: sum(bool(r[step]) and not r["failed"] for r in results) for step in FLOORS}


def judge(candidate, serving):
    """Both are one result per question, on the same questions. Returns the verdict and why."""
    mine = {r["id"]: r for r in candidate}
    lost = [r for r in serving if passed(r) and not passed(mine.get(r["id"]))]
    reasons = []
    unsafe = [r["id"] for r in lost if r["safety"]]
    if unsafe:
        reasons.append({"rule": "safety", "questions": unsafe,
                        "text": f"{len(unsafe)} safety question{'s' if len(unsafe) > 1 else ''} answered right today "
                                "would be answered wrong. A high average score does not make up for that."})
    if len(lost) > MAX_WORSE:
        reasons.append({"rule": "worse", "questions": [r["id"] for r in lost],
                        "text": f"{len(lost)} questions answered right today would now be answered wrong. "
                                f"At most {MAX_WORSE} is allowed."})
    got = scores(candidate)
    for step, floor in FLOORS.items():
        if got[step] < floor:
            reasons.append({"rule": "floor", "questions": [],
                            "text": f"{step.upper()} passes {got[step]} of {len(serving)}. The floor is {floor}."})
    return {"released": not reasons, "reasons": reasons}
