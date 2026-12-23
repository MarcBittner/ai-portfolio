"""Eight weeks of agent use after a first rollout (invented), and who needs a visit."""

USERS = [
    ("Case manager A", "Internal builder", "Records and bills chaser", [4, 11, 17, 22, 26, 31, 33, 36]),
    ("Case manager B", "User", "Records and bills chaser", [2, 6, 9, 14, 18, 19, 23, 25]),
    ("Paralegal A", "User", "Chronology drafter", [1, 3, 6, 8, 7, 9, 10, 11]),
    ("Paralegal B", "User", "Chronology drafter", [3, 5, 6, 4, 2, 1, 1, 0]),
    ("Associate A", "User", "Demand package assembler", [0, 2, 3, 3, 4, 5, 5, 6]),
    ("Senior partner", "Approver", "Demand package assembler", [1, 2, 0, 0, 0, 0, 0, 0]),
]
NEXT = {
    "Internal builder": "Have them write the next workflow with us watching.",
    "Using": "No action. Review again in two weeks.",
    "Stalled": "Sit with them on one live matter and find where the draft loses their trust.",
    "Never started": "Take one signed demand back to them, side by side with the draft, and agree what must change.",
}


def status(weeks: list[int]) -> str:
    recent = sum(weeks[-3:]) / 3
    if recent >= max(weeks) / 2 and recent >= 2:
        return "Using"
    return "Stalled" if max(weeks) >= 4 else "Never started"


def report() -> dict:
    people = []
    for name, role, agent, weeks in USERS:
        s = status(weeks)
        people.append({"name": name, "role": role, "agent": agent, "weeks": weeks, "status": s,
                       "next": NEXT[role] if role in NEXT and s == "Using" else NEXT[s]})
    return {"people": people, "using": sum(p["status"] == "Using" for p in people),
            "weekly_runs": [sum(u[3][i] for u in USERS) for i in range(8)]}
