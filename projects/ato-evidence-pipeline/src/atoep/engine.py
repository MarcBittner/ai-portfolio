import datetime as dt
import uuid

from atoep.library import BY_ID, CHECKS, CONTROL_TEXT, SLA_DAYS, SNAPSHOTS

BLOCKING = ("high",)
RUNS: dict[str, dict] = {}
MAX_RUNS = 200


def passes(check: dict, fields: dict) -> bool:
    if check["field"] not in fields:
        return False
    v = fields[check["field"]]
    if check["op"] == "eq":
        return v == check["value"]
    if check["op"] == "le":
        return isinstance(v, (int, float)) and v <= check["value"]
    return False


def evaluate(resources: list[dict]) -> list[dict]:
    out = []
    for c in CHECKS:
        for r in resources:
            if r["rtype"] != c["rtype"]:
                continue
            out.append({"check": c["id"], "resource": r["id"], "ok": passes(c, r["fields"]),
                        "observed": r["fields"].get(c["field"], "missing"), "required": f"{c['field']} {c['op']} {c['value']}"})
    return out


def control_status(results: list[dict]) -> dict[str, dict]:
    ctl: dict[str, dict] = {}
    for r in results:
        for n in BY_ID[r["check"]]["nist"]:
            e = ctl.setdefault(n, {"control": n, "text": CONTROL_TEXT[n], "pass": 0, "fail": 0, "checks": set(), "failing": []})
            e["checks"].add(r["check"])
            if r["ok"]:
                e["pass"] += 1
            else:
                e["fail"] += 1
                e["failing"].append(f"{r['check']} {r['resource']}")
    for e in ctl.values():
        e["checks"] = sorted(e["checks"])
        e["status"] = "implemented" if e["fail"] == 0 else "not implemented" if e["pass"] == 0 else "partially implemented"
    return dict(sorted(ctl.items()))


def poam(results: list[dict], today: dt.date) -> list[dict]:
    items = []
    bad = [r for r in results if not r["ok"]]
    bad.sort(key=lambda r: (list(SLA_DAYS).index(BY_ID[r["check"]]["sev"]), r["check"], r["resource"]))
    for i, r in enumerate(bad, 1):
        c = BY_ID[r["check"]]
        due = today + dt.timedelta(days=SLA_DAYS[c["sev"]])
        items.append({
            "id": f"POAM-{i:03d}", "weakness": f"{c['title']} fails on {r['resource']}", "check": c["id"], "resource": r["resource"],
            "controls": c["nist"], "severity": c["sev"], "source": f"{c['service']} rule {c['rule']}", "owner": c["owner"],
            "scheduled_completion": due.isoformat(), "status": "open",
            "milestones": [f"Owner confirms scope by {(today + dt.timedelta(days=5)).isoformat()}",
                           f"Fix merged by {(today + dt.timedelta(days=SLA_DAYS[c['sev']] // 2)).isoformat()}",
                           f"Rule re-run clean and evidence attached by {due.isoformat()}"],
        })
    return items


def gate(results: list[dict]) -> dict:
    blockers = [r for r in results if not r["ok"] and BY_ID[r["check"]]["sev"] in BLOCKING]
    return {"exit_code": 1 if blockers else 0, "blockers": [f"{r['check']} {r['resource']}" for r in blockers]}


def readiness(ctl: dict, items: list[dict], g: dict) -> dict:
    n = len(ctl)
    ok = sum(c["status"] == "implemented" for c in ctl.values())
    if g["blockers"]:
        label = "Not ready: high-severity weaknesses must be fixed before the package goes to the authorizing official"
    elif items:
        label = "Ready to submit with a POA&M: remaining weaknesses are scheduled"
    else:
        label = "Ready to submit: no open weaknesses in the evidence"
    return {"controls": n, "implemented": ok, "open_items": len(items), "label": label,
            "note": "This is a readiness reading of synthetic evidence. Only an authorizing official grants an authorization."}


def new_run(snapshot: str, today: dt.date | None = None) -> dict:
    snap = SNAPSHOTS[snapshot]
    today = today or dt.date.today()
    results = evaluate(snap["resources"])
    ctl = control_status(results)
    items = poam(results, today)
    g = gate(results)
    run = {"id": uuid.uuid4().hex[:10], "snapshot": snapshot, "label": snap["label"], "date": today.isoformat(),
           "results": results, "controls": ctl, "poam": items, "gate": g, "readiness": readiness(ctl, items, g),
           "pii": [r["id"] for r in snap["resources"] if r["fields"].get("data") == "PII"]}
    if len(RUNS) >= MAX_RUNS:
        RUNS.pop(next(iter(RUNS)))
    RUNS[run["id"]] = run
    return run


def gate_log(run: dict) -> str:
    lines = [f"$ scan --snapshot '{run['label']}'", f"{len(run['results'])} evaluations, {sum(not r['ok'] for r in run['results'])} failed"]
    for r in run["results"]:
        if not r["ok"]:
            c = BY_ID[r["check"]]
            mark = "BLOCK" if c["sev"] in BLOCKING else "warn "
            lines.append(f"{mark} {r['check']} {c['sev']:<8} {r['resource']}: {c['title']} [{', '.join(c['nist'])}]")
    lines.append("gate: " + ("FAILED, high-severity weaknesses block the merge" if run["gate"]["exit_code"] else "passed"))
    lines.append(f"exit code {run['gate']['exit_code']}")
    return "\n".join(lines)


def ssp_statement(ctl: dict) -> str:
    base = f"{ctl['control']}: {ctl['text']} Status: {ctl['status']}. Evidence: {ctl['pass']} of {ctl['pass'] + ctl['fail']} automated checks pass"
    base += f" ({', '.join(ctl['checks'])})."
    if ctl["failing"]:
        base += f" Not met on: {'; '.join(ctl['failing'])}. See the POA&M."
    return base


def ssp_markdown(run: dict) -> str:
    out = [f"# System Security Plan: control implementation (synthetic)\n\nEvidence date {run['date']}. Source: {run['label']}.\n"]
    for c in run["controls"].values():
        out.append(f"## {c['control']}\n{ssp_statement(c)}\n")
    if run["pii"]:
        out.append("## Privacy impact assessment input\nStores holding personal data: " + ", ".join(run["pii"]) + ".\n")
    return "\n".join(out)


def selftest() -> list[dict]:
    rows = []
    for c in CHECKS:
        good = {c["field"]: c["value"]}
        if isinstance(c["value"], bool):
            bad = {c["field"]: not c["value"]}
        elif isinstance(c["value"], str):
            bad = {c["field"]: "none"}
        else:
            bad = {c["field"]: c["value"] + 1}
        rows.append({"check": c["id"], "title": c["title"], "good_passes": passes(c, good), "bad_fails": not passes(c, bad),
                     "missing_fails": not passes(c, {})})
    return rows
