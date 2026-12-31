"""Removes the provider's access on paper, given the steps done so far."""
from .estate import WORKLOADS

BY_ID = {w["id"]: w for w in WORKLOADS}


def counted(workload, done):
    """A step counts only when the steps it depends on count too."""
    steps = {s["id"]: s for s in workload["steps"]}
    good = set()
    while True:
        more = {i for i in done if i in steps and i not in good and set(steps[i]["needs"]) <= good}
        if not more:
            break
        good |= more
    early = [{"id": i, "title": steps[i]["title"], "needs": [steps[n]["title"] for n in steps[i]["needs"] if n not in good]} for i in steps if i in done and i not in good]
    return good, early


def order(workload, done):
    steps = {s["id"]: s for s in workload["steps"]}
    placed, out = set(done), []
    while len(placed & set(steps)) < len(steps):
        ready = [s for s in workload["steps"] if s["id"] not in placed and set(s["needs"]) <= placed]
        out.append(ready[0])
        placed.add(ready[0]["id"])
    return out


def rehearse(done):
    results = []
    for w in WORKLOADS:
        good, early = counted(w, done)
        breaks = [t for t in w["ties"] if t["fixed_by"] not in good]
        results.append({"id": w["id"], "name": w["name"], "ready": not breaks, "breaks": breaks, "early": early, "next": [s["title"] for s in order(w, good)]})
    return {"workloads": results, "ready": sum(r["ready"] for r in results), "total": len(results), "breaks": sum(len(r["breaks"]) for r in results)}
