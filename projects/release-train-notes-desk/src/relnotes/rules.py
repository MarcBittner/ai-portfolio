import re
from datetime import date, timedelta

CHECKS = {"tests": "Tests passed", "ux": "UX sign-off", "rollback": "Rollback plan", "note": "Release note approved"}
ID = re.compile(r"\bHUB-\d+\b", re.IGNORECASE)


def working_days(today: date, ship: date) -> int:
    return sum((today + timedelta(days=i)).weekday() < 5 for i in range(1, (ship - today).days + 1))


def order(release_id: str) -> tuple:
    return tuple(int(p) for p in release_id.split("."))


def reasons(state: dict, f: dict, today: date) -> list[str]:
    release = next(r for r in state["releases"] if r["id"] == f["release"])
    by_id = {x["id"]: x for x in state["features"]}
    left = working_days(today, release["ship"])
    out = []
    if f["build_days"] > left:
        out.append(f"Will miss the date: {f['build_days']} working days of work, {left} left")
    elif f["build_days"]:
        out.append(f"Still being built: {f['build_days']} working days left")
    for need in f["needs"]:
        other = by_id[need]
        if order(other["release"]) > order(f["release"]):
            out.append(f"Needs {need}, which now ships in {other['release']}")
        elif other["release"] == f["release"] and reasons(state, other, today):
            out.append(f"Needs {need}, which is not ready")
    if f["blocker"]:
        out.append(f"Blocked: {f['blocker']['text']}")
    missing = [label for key, label in CHECKS.items() if key not in f["checks"]]
    if missing:
        out.append("Missing: " + ", ".join(missing))
    return out


def board(state: dict, today: date) -> dict:
    releases = []
    for r in state["releases"]:
        features = []
        for f in state["features"]:
            if f["release"] != r["id"]:
                continue
            why = reasons(state, f, today)
            late = f["build_days"] > working_days(today, r["ship"])
            status = "Ready" if not why else "Will miss" if late else "Not ready"
            features.append({**f, "status": status, "reasons": why})
        open_count = sum(bool(f["reasons"]) for f in features)
        verdict = "Published" if r["published"] else "Go" if features and not open_count else "Hold"
        releases.append({**r, "ship": r["ship"].isoformat(), "working_days": working_days(today, r["ship"]),
                         "verdict": verdict, "not_ready": open_count, "features": features})
    return {"releases": releases, "checks": CHECKS, "standup": standup(releases)}


def standup(releases: list) -> list[str]:
    lines = []
    for r in releases:
        if r["published"]:
            continue
        for f in r["features"]:
            b = f["blocker"]
            if b:
                lines.append(f"Blocker on {f['id']} ({r['id']}), open {b['days']} days, owner {b['owner']}: {b['text']}")
        for f in r["features"]:
            for why in f["reasons"]:
                if why.startswith(("Will miss", "Needs")):
                    lines.append(f"Risk on {f['id']} ({r['id']}): {why}")
        for f in r["features"]:
            if not f["build_days"]:
                missing = [CHECKS[k] for k in CHECKS if k not in f["checks"]]
                if missing:
                    lines.append(f"Waiting on {f['id']} ({r['id']}): {', '.join(missing)}")
    return lines


def notes(release: dict, features: list) -> dict:
    mine = [f for f in features if f["release"] == release["id"]]
    body = [f"{release['name']} release notes"]
    for kind in ("New", "Improved", "Fixed"):
        group = [f"- {f['note']} ({f['id']})" for f in mine if f["kind"] == kind]
        if group:
            body += ["", kind, *group]
    new = sum(f["kind"] == "New" for f in mine)
    teams = ", ".join(sorted({f["team"] for f in mine}))
    return {
        "notes": "\n".join(body),
        "customers": f"{release['name']} is live. " + " ".join(f["note"] for f in mine),
        "support": "Expect questions about:\n" + "\n".join(f"- {f['id']} {f['title']}" for f in mine),
        "stakeholders": f"{release['name']} shipped {len(mine)} items ({new} new). Teams: {teams}.",
    }


def check_draft(state: dict, release_id: str, text: str, today: date) -> dict:
    by_id = {f["id"]: f for f in state["features"]}
    seen: list[str] = []
    problems = []
    for line in text.splitlines():
        ids = [i.upper() for i in ID.findall(line)]
        if not ids and line.lstrip().startswith(("-", "*")):
            problems.append(f"No item number, cannot be traced: {line.strip()}")
        seen += ids
    for fid in dict.fromkeys(seen):
        f = by_id.get(fid)
        if f is None:
            problems.append(f"{fid} is announced but does not exist")
        elif f["release"] != release_id:
            problems.append(f"{fid} is announced but ships in {f['release']}, not {release_id}")
        elif reasons(state, f, today):
            problems.append(f"{fid} is announced but is not ready")
    problems += [f"{f['id']} is in the release but the draft leaves it out"
                 for f in state["features"] if f["release"] == release_id and f["id"] not in seen]
    return {"ok": not problems, "problems": problems}
