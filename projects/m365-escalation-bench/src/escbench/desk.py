"""Queue order, the test of a diagnosis and the write-up. No state: the page sends what was opened."""

from escbench.data import BY_ID, TICKETS

RANK = {"P1": 0, "P2": 1, "P3": 2}


class Refused(Exception):
    pass


def queue(closed=()):
    rows = [
        {k: t[k] for k in ("id", "title", "client", "area", "priority", "users", "report")}
        | {"left_min": t["sla_min"] - t["opened_min"], "closed": t["id"] in closed}
        for t in TICKETS
    ]
    rows.sort(key=lambda r: (r["closed"], r["left_min"] >= 0, RANK[r["priority"]], r["left_min"]))
    open_rows = [r for r in rows if not r["closed"]]
    areas = {}
    for r in open_rows:
        areas[r["area"]] = areas.get(r["area"], 0) + 1
    return {"tickets": rows, "open": len(open_rows), "breached": sum(r["left_min"] < 0 for r in open_rows),
            "users_waiting": sum(r["users"] for r in open_rows), "areas": areas}


def ticket(tid):
    t = BY_ID[tid]
    return {k: t[k] for k in ("id", "title", "client", "area", "priority", "users", "report")} | {
        "checks": [{k: c[k] for k in ("id", "label", "where")} for c in t["checks"]],
        "causes": [{k: c[k] for k in ("id", "label")} for c in t["causes"]],
        "fixes": [{k: f[k] for k in ("id", "label")} for f in t["fixes"]],
    }


def check(tid, cid):
    return next(c for c in BY_ID[tid]["checks"] if c["id"] == cid)


def _label(t, cid):
    return next(c["label"] for c in t["checks"] if c["id"] == cid)


def diagnose(tid, cause, seen):
    t = BY_ID[tid]
    c = next(c for c in t["causes"] if c["id"] == cause)
    if cause != t["answer"]:
        if c["ruled_out_by"] in seen:
            return {"verdict": "ruled_out", "text": c["why"]}
        return {"verdict": "unproven", "text": f"Not shown yet. Open '{_label(t, c['ruled_out_by'])}' to test it."}
    missing = [_label(t, p) for p in t["proof"] if p not in seen]
    if missing:
        return {"verdict": "unproven", "text": "Possible, not proven. Still to open: " + ", ".join(missing) + "."}
    return {"verdict": "confirmed", "text": "Confirmed by: " + ", ".join(_label(t, p) for p in t["proof"]) + "."}


def resolve(tid, cause, fix, seen):
    t = BY_ID[tid]
    d = diagnose(tid, cause, seen)
    if d["verdict"] != "confirmed":
        raise Refused("No fix before the cause is confirmed. " + d["text"])
    f = next(f for f in t["fixes"] if f["id"] == fix)
    if not f["safe"]:
        raise Refused("Refused. " + f["why"])
    label = next(c["label"] for c in t["causes"] if c["id"] == cause)
    plan = t["change"]
    evidence = [f"{_label(t, p)}: {'; '.join(check(tid, p)['lines'])}" for p in t["proof"]]
    update = (
        f"Subject: {t['id']} {t['title']}\n\n"
        f"We found the cause: {label[0].lower() + label[1:]}.\n"
        f"Next: {f['label']}. {f['why']}\n"
        f"When: {plan['window']}.\n"
        f"We will confirm with you once this is true: {plan['test']}"
    )
    article = "\n".join(
        [f"KB: {t['title']}", "", "Symptom", t["report"].removeprefix("Service desk: "), "", "Evidence", *evidence,
         "", "Cause", label, "", "Fix", *[f"{i}. {s}" for i, s in enumerate(plan["steps"], 1)],
         "", "Test", plan["test"], "", "Roll back", plan["rollback"], "",
         "Do not", *[f"{x['label']}. {x['why']}" for x in t["fixes"] if not x["safe"]]]
    )
    return {"fix": f["label"], "why": f["why"], "change": plan, "update": update, "article": article}
