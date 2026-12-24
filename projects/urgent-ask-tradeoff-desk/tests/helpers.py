from askdesk.model import Plan


def person(pid, focus=6, out=(), oncall=(), **skills):
    return {"id": pid, "name": pid.upper(), "role": "engineer", "focus": focus, "skills": skills,
            "out": list(out), "oncall": list(oncall)}


def item(iid, due, *tasks, fixed=False, state="committed"):
    """tasks: (discipline, hours) or (discipline, hours, [after])"""
    return {"id": iid, "title": f"Work {iid}", "due": due, "fixed": fixed, "state": state,
            "tasks": [{"id": f"{iid}{n}", "title": f"{t[0]} {n}", "discipline": t[0], "hours": t[1],
                       "after": list(t[2]) if len(t) > 2 else []} for n, t in enumerate(tasks, 1)]}


def plan(people, items, **extra):
    """Starts Monday 11 January 2027. Day 0 is that Monday, day 5 is Monday the 18th."""
    return Plan.model_validate({"start": "2027-01-11", "people": people, "items": items, **extra})


def ships(result):
    return {i["id"]: i["ship"] for i in result["items"]}
