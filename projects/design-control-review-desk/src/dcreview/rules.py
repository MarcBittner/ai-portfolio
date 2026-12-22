"""The review checks. Each finding carries the record change that would close it, so the desk can re-run."""

from __future__ import annotations

import copy
from collections.abc import Callable

from .data import RELEASES, test

MAJOR, MINOR = "major", "minor"


def _checks(r: dict):
    """Yield (key, area, severity, reference, message, action, fix)."""
    tests = {t["id"]: t for t in r["tests"]}
    reqs = {q["id"]: q for q in r["requirements"]}

    for q in r["requirements"]:
        if not any(a in r["architecture"] for a in q["arch"]):
            yield (f"arch:{q['id']}", "Design controls", MAJOR, "IEC 62304 5.3",
                   f"{q['id']} is not allocated to any architecture item.",
                   "Allocate the requirement in the architecture document.",
                   lambda q=q: (r["architecture"].append(f"ARC-{q['id']}"), q.update(arch=[f"ARC-{q['id']}"])))
        linked = [tests[t] for t in q["tests"] if t in tests]
        if not linked:
            def add(q=q):
                t = f"VT-{q['id'][4:]}"
                r["tests"].append(test(t, "pass", r["build"]))
                q.update(tests=[t])
            yield (f"trace:{q['id']}", "Verification", MAJOR, "IEC 62304 5.7.1",
                   f"{q['id']} has no verification test.", "Write and run a test traced to the requirement.", add)
        for t in linked:
            if t["result"] != "pass":
                yield (f"fail:{t['id']}", "Verification", MAJOR, "IEC 62304 5.7",
                       f"{t['id']} for {q['id']} did not pass.", "Resolve the failure and retest.",
                       lambda t=t: t.update(result="pass", build=r["build"]))
            elif t["build"] != r["build"]:
                yield (f"stale:{t['id']}", "Verification", MAJOR, "IEC 62304 5.7.3",
                       f"{t['id']} ({q['id']}) ran on build {t['build']}; the release build is {r['build']}.",
                       "Rerun on the release build, or record a justified regression analysis.",
                       lambda t=t: t.update(build=r["build"]))

    for v in r["reviews"]:
        if v["class"] in ("B", "C") and v["reviewer"] in ("", v["author"]):
            yield (f"review:{v['unit']}", "Code review", MAJOR if v["class"] == "C" else MINOR,
                   "IEC 62304 5.5 and site review procedure",
                   f"{v['unit']} (class {v['class']}) has no independent code review.",
                   "Have a second engineer review and sign the record.",
                   lambda v=v: v.update(reviewer="second-reviewer"))

    for k in r["risks"]:
        if k["control"] not in reqs:
            def control(k=k):
                q = f"SRS-{k['id'][4:]}9"
                t = f"VT-{q[4:]}"
                a = r["architecture"][0]
                r["requirements"].append({"id": q, "text": f"Control for: {k['hazard']}.", "class": "B",
                                          "arch": [a], "tests": [t]})
                r["tests"].append(test(t, "pass", r["build"]))
                k.update(control=q)
            yield (f"risk:{k['id']}", "Risk management", MAJOR, "ISO 14971 7.2; IEC 62304 7.3",
                   f"{k['id']} ({k['hazard']}) has no risk control traced to a requirement.",
                   "Define the control, add the requirement and verify it.", control)
        if k["use_related"] and not k["usability_eval"]:
            yield (f"usability:{k['id']}", "Usability", MAJOR, "IEC 62366-1 5.9",
                   f"{k['id']} is a use-related risk with no summative usability evaluation.",
                   "Run the evaluation with intended users and file the report.",
                   lambda k=k: k.update(usability_eval="UE-01"))

    for s in r["soup"]:
        if not s["version"]:
            yield (f"soupver:{s['name']}", "SOUP and tools", MAJOR, "IEC 62304 8.1.2",
                   f"SOUP item {s['name']} has no recorded version.", "Pin and record the version.",
                   lambda s=s: s.update(version="pinned"))
        if not s["anomaly_review"]:
            yield (f"soupanom:{s['name']}", "SOUP and tools", MAJOR, "IEC 62304 7.1.3",
                   f"Published anomaly list for {s['name']} has not been evaluated.",
                   "Review the anomaly list against the hazards and record the result.",
                   lambda s=s: s.update(anomaly_review="reviewed"))

    for t in r["tools"]:
        if not t["validation"]:
            yield (f"tool:{t['name']}", "SOUP and tools", MAJOR, "ISO 13485 4.1.6",
                   f"Non-product tool '{t['name']}' ({t['use']}) has no validation record.",
                   "Validate for intended use, scaled to risk, and file the record.",
                   lambda t=t: t.update(validation="VAL-new"))

    for v in r["vulns"]:
        if v["severity"] in ("critical", "high") and not v["assessment"]:
            yield (f"vuln:{v['id']}", "Cybersecurity", MAJOR, "FDA premarket cybersecurity guidance",
                   f"{v['id']}: {v['severity']} vulnerability in {v['component']} has no exploitability assessment.",
                   "Assess exploitability and patient-safety impact; patch or justify.",
                   lambda v=v: v.update(assessment="assessed and patched"))

    for n in r["ncs"]:
        if n["status"] == "closed" and n["capa"] and not n["effectiveness"]:
            yield (f"capa:{n['id']}", "Nonconformance and CAPA", MINOR, "ISO 13485 8.5.2",
                   f"{n['id']} is closed but {n['capa']} has no effectiveness check.",
                   "Define the effectiveness criterion and record the check.",
                   lambda n=n: n.update(effectiveness="check recorded"))


def evaluate(release_id: str, fixed: list[str] | None = None) -> dict:
    record = copy.deepcopy(RELEASES[release_id])
    wanted = set(fixed or [])
    while True:
        fix: Callable | None = next((c[6] for c in _checks(record) if c[0] in wanted), None)
        if fix is None:
            break
        fix()
    findings = [dict(zip(("key", "area", "severity", "reference", "message", "action"), c[:6], strict=True))
                for c in _checks(record)]
    major = sum(f["severity"] == MAJOR for f in findings)
    if major:
        disposition = "Not ready for release"
    elif findings:
        disposition = "Ready with observations"
    else:
        disposition = "Ready for quality approval"
    return {"id": release_id, "record": record, "findings": findings, "major": major,
            "minor": len(findings) - major, "disposition": disposition, "matrix": matrix(record)}


def matrix(r: dict) -> list[dict]:
    tests = {t["id"]: t for t in r["tests"]}
    rows = []
    for q in r["requirements"]:
        linked = [tests[t] for t in q["tests"] if t in tests]
        rows.append({
            "requirement": q["id"], "class": q["class"], "text": q["text"],
            "risks": [k["id"] for k in r["risks"] if k["control"] == q["id"]],
            "architecture": [a for a in q["arch"] if a in r["architecture"]],
            "tests": [f"{t['id']} {t['result']} @{t['build']}" for t in linked],
            "complete": bool(linked) and any(a in r["architecture"] for a in q["arch"])
            and all(t["result"] == "pass" and t["build"] == r["build"] for t in linked),
        })
    return rows


def packet(result: dict) -> str:
    r = result["record"]
    out = [f"# Software quality review: {r['title']} ({r['build']})", "",
           f"Team: {r['team']}. Change: {r['change']}", "",
           f"Disposition: **{result['disposition']}** ({result['major']} major, {result['minor']} minor)", "",
           "## Traceability", "",
           "| Requirement | Class | Risks | Architecture | Verification |", "|---|---|---|---|---|"]
    for m in result["matrix"]:
        out.append(f"| {m['requirement']} | {m['class']} | {', '.join(m['risks']) or '-'} | "
                   f"{', '.join(m['architecture']) or 'MISSING'} | {', '.join(m['tests']) or 'MISSING'} |")
    out += ["", "## Open findings", ""]
    out += [f"- [{f['severity']}] {f['reference']}: {f['message']} Action: {f['action']}"
            for f in result["findings"]] or ["None."]
    out += ["", "## SOUP", ""]
    out += [f"- {s['name']} {s['version'] or '(no version)'}: {s['anomaly_review'] or 'anomaly list not evaluated'}"
            for s in r["soup"]]
    out += ["", "Synthetic records. Not a regulatory determination; a quality approver signs the real one."]
    return "\n".join(out) + "\n"
