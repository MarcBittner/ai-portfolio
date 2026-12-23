"""Checks over the trace graph. Visitor actions are replayed on a copy, so the service keeps no state."""

from __future__ import annotations

import copy
import hashlib
import json

from .data import RELEASES, item

ASIL_INDEPENDENT = ("C", "D")
CHILD = {"product": "system", "system": "software", "software": "design", "design": "code"}
LABEL = {"product": "product requirement", "system": "system requirement", "software": "software requirement",
         "design": "design element", "code": "code unit", "test": "test case", "anomaly": "anomaly"}


def index(r):
    return {i["id"]: i for i in r["items"]}


def downstream(r, start):
    seen, stack = [], [start]
    while stack:
        node = stack.pop()
        for ln in r["links"]:
            if ln["up"] == node and ln["down"] not in seen:
                seen.append(ln["down"])
                stack.append(ln["down"])
    return seen


def upstream(r, start):
    seen, stack = [], [start]
    while stack:
        node = stack.pop()
        for ln in r["links"]:
            if ln["down"] == node and ln["up"] not in seen:
                seen.append(ln["up"])
                stack.append(ln["up"])
    return seen


def _finding(key, kind, area, process, message, fix_label):
    return {"key": key, "item": key.split(":", 1)[1], "kind": kind, "area": area, "process": process,
            "message": message, "fix": fix_label}


def findings(r):
    by = index(r)
    out = []
    for ln in r["links"]:
        up, down = by[ln["up"]], by[ln["down"]]
        if up["rev"] > ln["seen_rev"] and down["kind"] != "anomaly":
            out.append(_finding(f"suspect:{down['id']}", "nonconformity", "Change impact", "SUP.10",
                                f"{up['id']} changed to revision {up['rev']}. {down['id']} was last checked against "
                                f"revision {ln['seen_rev']}.",
                                f"Update {down['id']} and confirm the link"))
    linked_down = {ln["up"]: [] for ln in r["links"]}
    for ln in r["links"]:
        linked_down[ln["up"]].append(by[ln["down"]]["kind"])
    for i in r["items"]:
        kids = linked_down.get(i["id"], [])
        if i["kind"] in CHILD and CHILD[i["kind"]] not in kids:
            want = LABEL[CHILD[i["kind"]]]
            process = {"product": "SYS.2", "system": "SWE.1", "software": "SWE.2", "design": "SWE.3"}[i["kind"]]
            out.append(_finding(f"gap:{i['id']}", "nonconformity", "Allocation", process,
                                f"{i['id']} has no {want}.", f"Add and link a {want}"))
        if i["kind"] == "software" and "test" not in kids:
            out.append(_finding(f"untested:{i['id']}", "nonconformity", "Verification linkage", "SWE.6",
                                f"{i['id']} has no test case.", "Add, link and run a test case"))
        if i["kind"] == "test":
            if i["result"] != "pass":
                out.append(_finding(f"fail:{i['id']}", "quality risk", "Verification", "SWE.6",
                                    f"{i['id']} failed on build {i['build']}.", "Fix the fault and rerun"))
            elif i["build"] != r["build"]:
                out.append(_finding(f"stale:{i['id']}", "nonconformity", "Verification", "SUP.8",
                                    f"{i['id']} passed on build {i['build']}, not on release build {r['build']}.",
                                    "Rerun on the release build"))
        if i["kind"] == "anomaly" and i["result"] == "open":
            out.append(_finding(f"anomaly:{i['id']}", "quality risk", "Problem resolution", "SUP.9",
                                f"{i['id']} is open: {i['title']}.", "Verify the fix and close the anomaly"))
        elif i["kind"] in ("system", "software", "design", "code"):
            if not i["reviewer"]:
                out.append(_finding(f"review:{i['id']}", "nonconformity", "Objective evidence", "SUP.1",
                                    f"{i['id']} has no review record.", "Hold the review and file the record"))
            elif i["asil"] in ASIL_INDEPENDENT and i["reviewer"] == i["owner"]:
                out.append(_finding(f"review:{i['id']}", "nonconformity", "Independent review", "SUP.1",
                                    f"{i['id']} is ASIL {i['asil']} and was reviewed only by its author.",
                                    "Have a second engineer review it"))
    return out


def _add(r, parent, kind, prefix):
    n = parent["id"].split("-")[1]
    new = item(f"{prefix}-{n}", kind, f"{LABEL[kind].capitalize()} for: {parent['title']}", parent["asil"],
               "eng-c", "eng-a")
    if kind == "test":
        new.update(result="pass", build=r["build"])
    r["items"].append(new)
    r["links"].append({"up": parent["id"], "down": new["id"], "seen_rev": parent["rev"]})


def _fix(r, key):
    kind, target = key.split(":", 1)
    by = index(r)
    i = by[target]
    if kind == "suspect":
        for ln in r["links"]:
            if ln["down"] == target:
                ln["seen_rev"] = by[ln["up"]]["rev"]
        if i["kind"] == "test":
            i.update(result="pass", build=r["build"])
        else:
            i["rev"] += 1
            i["reviewer"] = "eng-b" if i["owner"] != "eng-b" else "eng-a"
    elif kind == "gap":
        prefix = {"system": "SYS", "software": "SWR", "design": "DES", "code": "UNIT"}[CHILD[i["kind"]]]
        _add(r, i, CHILD[i["kind"]], prefix)
    elif kind == "untested":
        _add(r, i, "test", "TC")
    elif kind in ("fail", "stale"):
        i.update(result="pass", build=r["build"])
    elif kind == "anomaly":
        i["result"] = "closed"
    elif kind == "review":
        i["reviewer"] = "eng-b" if i["owner"] != "eng-b" else "eng-a"


def replay(release_id, actions):
    r = copy.deepcopy(RELEASES[release_id])
    closed, changes = [], []
    for a in actions:
        if a["type"] == "change":
            i = index(r).get(a["key"])
            if i and i["kind"] in ("product", "system", "software"):
                i["rev"] += 1
                changes.append({"item": i["id"], "rev": i["rev"], "reason": a.get("cause", ""),
                                "impacted": downstream(r, i["id"])})
            continue
        found = next((f for f in findings(r) if f["key"] == a["key"]), None)
        if found:
            _fix(r, a["key"])
            closed.append({**found, "cause": a["cause"], "action": a["action"],
                           "verified": not any(f["key"] == a["key"] for f in findings(r))})
    return r, closed, changes


def pct(done, total):
    return {"done": done, "total": total, "percent": round(100 * done / total) if total else 100}


def measures(r, open_, closed):
    by = index(r)
    kinds = lambda k: [i for i in r["items"] if i["kind"] == k]  # noqa: E731
    child_kinds = lambda i: {by[ln["down"]]["kind"] for ln in r["links"] if ln["up"] == i["id"]}  # noqa: E731
    products = [i for i in r["items"] if i["kind"] in CHILD]
    tests = kinds("test")
    reviewable = [i for i in r["items"] if i["kind"] in ("system", "software", "design", "code")]
    flagged = {f["item"] for f in open_}
    return {
        "Requirement coverage": pct(sum(CHILD[i["kind"]] in child_kinds(i) for i in products), len(products)),
        "Verification linkage": pct(sum("test" in child_kinds(i) for i in kinds("software")), len(kinds("software"))),
        "Passing on release build": pct(sum(t["result"] == "pass" and t["build"] == r["build"] for t in tests),
                                        len(tests)),
        "Review status": pct(sum(not any(f["key"] == f"review:{i['id']}" for f in open_) for i in reviewable),
                             len(reviewable)),
        "Action closure": pct(len(closed), len(closed) + len(open_)),
        "Baseline completeness": pct(sum(i["id"] not in flagged for i in r["items"]), len(r["items"])),
    }


def rows(r):
    by = index(r)
    flagged = {f["item"] for f in findings(r)}
    out = []
    for sw in (i for i in r["items"] if i["kind"] == "software"):
        up, down = upstream(r, sw["id"]), downstream(r, sw["id"])
        ids = up[::-1] + [sw["id"]] + down
        row = {"asil": sw["asil"], "gaps": sorted(set(ids) & flagged)}
        for kind in LABEL:
            row[kind] = [
                f"{i} {by[i]['result']} @{by[i]['build']}" if kind == "test" else
                f"{i} {by[i]['result']}" if kind == "anomaly" else i
                for i in ids if by[i]["kind"] == kind
            ]
        out.append(row)
    return out


def baseline(r):
    stamp = json.dumps([r["build"], sorted((i["id"], i["rev"]) for i in r["items"])])
    return {"id": f"BL-{r['build']}-{hashlib.sha256(stamp.encode()).hexdigest()[:8]}",
            "configuration_items": len(r["items"])}


def evaluate(release_id, actions=()):
    r, closed, changes = replay(release_id, actions)
    open_ = findings(r)
    return {
        "release": release_id, "title": r["title"], "team": r["team"], "build": r["build"],
        "verdict": "Blocked" if open_ else "Ready to baseline",
        "findings": open_, "closed": closed, "changes": changes, "measures": measures(r, open_, closed),
        "rows": rows(r), "baseline": None if open_ else baseline(r),
        "items": [{**i, "up": upstream(r, i["id"]), "down": downstream(r, i["id"])} for i in r["items"]],
    }


def packet(res):
    out = [f"# Release evidence: {res['title']} (build {res['build']})", "",
           f"Team: {res['team']}. Verdict: **{res['verdict']}**."]
    if res["baseline"]:
        out.append(f"Baseline {res['baseline']['id']}, {res['baseline']['configuration_items']} configuration items.")
    out += ["", "## Measures", ""]
    out += [f"- {k}: {v['done']}/{v['total']} ({v['percent']}%)" for k, v in res["measures"].items()]
    cols = ["product", "system", "software", "design", "code", "test", "anomaly"]
    out += ["", "## Traceability", "", "| ASIL | " + " | ".join(LABEL[c] for c in cols) + " |",
            "|---" * (len(cols) + 1) + "|"]
    out += [f"| {m['asil']} | " + " | ".join(", ".join(m[c]) or "-" for c in cols) + " |" for m in res["rows"]]
    out += ["", "## Open findings", ""]
    out += [f"- {f['process']} {f['kind']}: {f['message']}" for f in res["findings"]] or ["None."]
    out += ["", "## Closed with corrective action", ""]
    out += [f"- {c['message']} Root cause: {c['cause']} Action: {c['action']} "
            f"Effect verified: {'yes' if c['verified'] else 'no'}." for c in res["closed"]] or ["None."]
    out += ["", "## Changes", ""]
    out += [f"- {c['item']} to revision {c['rev']}: {c['reason']} Impacted: {', '.join(c['impacted']) or 'none'}."
            for c in res["changes"]] or ["None raised in this session."]
    out += ["", "Invented records. Not a safety assessment."]
    return "\n".join(out) + "\n"
