"""Readiness scoring. The blockers decide which data classes may be used at all."""

from readiness_desk.firms import QUESTIONS

DIMENSIONS = ["data", "governance", "security", "workflow", "people", "vendors"]


def assess(answers: dict[str, int]) -> dict:
    scores = {}
    for dim in DIMENSIONS:
        values = [answers.get(q, 0) for d, q, _ in QUESTIONS if d == dim]
        scores[dim] = round(sum(values) / len(values), 1)
    overall = round(sum(answers.get(q, 0) for _, q, _ in QUESTIONS) / len(QUESTIONS), 1)
    stage = "Not ready" if overall < 1 else "Pilot ready" if overall < 1.75 else "Ready to scale"
    return {"scores": scores, "overall": overall, "stage": stage, "missing": missing(answers)}


CONTROLS = {
    "policy": ("G1", "Write the data-class policy: what may go to which tool"),
    "register": ("G2", "Name an approver and start the AI use register"),
    "sso": ("S1", "Put the AI tool behind single sign-on with logging"),
    "wall": ("S2", "Wall off and track material non-public information"),
    "rights": ("D2", "Make document access rights usable by the tool"),
    "no_training": ("V2", "Get no-training terms into the vendor contract"),
}

NEEDS = {
    "public": [],
    "internal": ["policy", "sso"],
    "investor_personal": ["policy", "register", "sso", "rights", "no_training"],
    "mnpi": ["policy", "register", "sso", "wall", "rights", "no_training"],
}


def missing(answers: dict[str, int]) -> list[str]:
    return [c for c, (q, _) in CONTROLS.items() if answers.get(q, 0) < 2]
