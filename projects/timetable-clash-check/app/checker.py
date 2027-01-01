"""Checks a seating result against the school. Imports nothing from the seating program.

school: the dict in app/schools. result: {"seats": {student: [class id]}, "missing": {student: [course]}, "lost": [student]}
"""

RULES = {
    "two_places": "No student is in two classes in one period",
    "class_size": "No class is over its size",
    "teacher_place": "No teacher is in two classes in one period",
    "answered": "Every request is seated or listed as missing",
    "lost_quietly": "Nobody who had every course yesterday loses one without being listed",
}


def check(school, result, yesterday):
    """[(rule, student or class or teacher)] for every broken rule."""
    classes = {c["id"]: c for c in school["classes"]}
    faults = []
    roll = {}
    taught = set()
    for c in school["classes"]:
        slot = (c["teacher"], c["period"])
        if slot in taught:
            faults.append(("teacher_place", c["id"]))
        taught.add(slot)
    for person in school["students"]:
        s = person["id"]
        ids = result["seats"].get(s, [])
        periods = [classes[i]["period"] for i in ids if i in classes]
        if len(set(periods)) < len(periods):
            faults.append(("two_places", s))
        for i in ids:
            roll[i] = roll.get(i, 0) + 1
        answered = sorted([classes[i]["course"] if i in classes else i for i in ids] + result["missing"].get(s, []))
        if answered != sorted(person["wants"]):
            faults.append(("answered", s))
        before = yesterday["seats"].get(s, [])
        if len(before) == len(person["wants"]) and len(ids) < len(person["wants"]) and s not in result["lost"]:
            faults.append(("lost_quietly", s))
    faults += [("class_size", i) for i, n in sorted(roll.items()) if i in classes and n > classes[i]["size"]]
    return faults
