from .data import CLASS_MINUTES, DRIFT_RULES, LESSONS, SPRINTS


def lesson_review(lesson: dict) -> dict:
    minutes = sum(m for _, m in lesson["segments"])
    findings = [
        {"cell": i, "text": cell, **rule}
        for i, cell in enumerate(lesson["cells"])
        for rule in DRIFT_RULES
        if rule["find"] in cell
    ]
    return {
        "id": lesson["id"],
        "title": lesson["title"],
        "minutes": minutes,
        "limit": CLASS_MINUTES,
        "fits": minutes <= CLASS_MINUTES,
        "over_by": max(0, minutes - CLASS_MINUTES),
        "segments": lesson["segments"],
        "findings": findings,
        "ready": minutes <= CLASS_MINUTES and not findings,
    }


def sprint_review(sprint_id: str, lessons: list[dict] | None = None) -> dict:
    lessons = LESSONS if lessons is None else lessons
    sprint = next(s for s in SPRINTS if s["id"] == sprint_id)
    reviews = [lesson_review(lesson) for lesson in lessons if lesson["sprint"] == sprint_id]
    return {"sprint": sprint, "lessons": reviews, "ready": all(r["ready"] for r in reviews)}


def apply_fixes(lesson: dict) -> int:
    n = 0
    for i, cell in enumerate(lesson["cells"]):
        for rule in DRIFT_RULES:
            if rule["find"] in cell:
                cell = cell.replace(rule["find"], rule["fix"])
                n += 1
        lesson["cells"][i] = cell
    return n
