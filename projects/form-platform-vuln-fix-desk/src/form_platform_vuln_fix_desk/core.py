"""Triage queue, proposed changes and the merge gate."""

import difflib
from pathlib import Path

from . import corpus, probes, scanner

ROOT = Path(__file__).parent
CANDIDATES = {"before": "Current code", "quick": "Quick patch", "after": "Proposed fix"}
EXPOSURE = {"anonymous": 3, "any signed-in tenant user": 2, "tenant admin": 1}
DATA = {"another tenant's records": 3, "cloud credentials": 3, "signed legal documents": 3}

FINDINGS = [
    {
        "id": "VULN-101", "module": "submissions", "title": "Submission read ignores the tenant", "severity": "critical",
        "who": "any signed-in tenant user", "at_risk": "another tenant's records", "owner": "Forms team",
        "impact": "Changing the id in the URL returns another customer's form submissions.",
        "interim": "Block cross-tenant ids at the gateway and search access logs for them.",
        "mitigation": "Put the tenant from the session into the query itself.",
    },
    {
        "id": "VULN-102", "module": "search", "title": "SQL injection in submission search", "severity": "critical",
        "who": "any signed-in tenant user", "at_risk": "another tenant's records", "owner": "Forms team",
        "impact": "A search term can rewrite the query and list every tenant's respondents.",
        "interim": "Turn the search box off behind its feature flag.",
        "mitigation": "Bind parameters and escape LIKE wildcards.",
    },
    {
        "id": "VULN-103", "module": "webhooks", "title": "Outbound webhook can reach internal addresses", "severity": "high",
        "who": "tenant admin", "at_risk": "cloud credentials", "owner": "Integrations team",
        "impact": "A webhook URL can point at the instance metadata service or a private host.",
        "interim": "Require IMDSv2 and deny egress to private ranges from the delivery workers.",
        "mitigation": "Require https and check every resolved address is public before sending.",
    },
    {
        "id": "VULN-104", "module": "esign", "title": "eSignature callback is not verified", "severity": "critical",
        "who": "anonymous", "at_risk": "signed legal documents", "owner": "Documents team",
        "impact": "Anyone who knows a document id can mark it signed.",
        "interim": "Allow-list the signing service addresses on the callback route.",
        "mitigation": "Verify an HMAC over the raw body with a constant-time comparison.",
    },
]
BY_ID = {f["id"]: f for f in FINDINGS}
SLA_HOURS = {"P0": 24, "P1": 72, "P2": 336}


def queue():
    out = []
    for f in FINDINGS:
        score = scanner.SEVERITY[f["severity"]] * EXPOSURE[f["who"]] * DATA[f["at_risk"]]
        priority = "P0" if score >= 18 else "P1" if score >= 6 else "P2"
        out.append({**f, "score": score, "priority": priority, "sla_hours": SLA_HOURS[priority]})
    return sorted(out, key=lambda x: (-x["score"], x["id"]))


def source(module, version):
    return (ROOT / version / f"{module}.py").read_text()


def diff(module, version):
    path = f"platform/{module}.py"
    lines = difflib.unified_diff(
        source(module, "before").splitlines(keepends=True), source(module, version).splitlines(keepends=True), f"a/{path}", f"b/{path}"
    )
    return "".join(lines)


def evaluate(finding_id, version, config, today=None):
    f = next(x for x in queue() if x["id"] == finding_id)
    module = f["module"]
    checks = probes.run(module, version)
    scan = scanner.report(source(module, version), module, config, today)
    attacks = [c for c in checks if c["kind"] == "attack"]
    legit = [c for c in checks if c["kind"] == "legitimate"]
    gate = [
        {"name": "Every attack is blocked", "ok": all(c["ok"] for c in attacks), "detail": f"{sum(c['ok'] for c in attacks)}/{len(attacks)} blocked"},
        {"name": "Legitimate requests still work", "ok": all(c["ok"] for c in legit), "detail": f"{sum(c['ok'] for c in legit)}/{len(legit)} pass"},
        {"name": "Scanner has no blocking finding", "ok": not any(s["blocks"] for s in scan), "detail": f"{sum(s['blocks'] for s in scan)} blocking"},
    ]
    return {"finding": f, "candidate": version, "checks": checks, "scan": scan, "gate": gate, "mergeable": all(g["ok"] for g in gate), "diff": diff(module, version)}


def change_request(result):
    f = result["finding"]
    gate = "\n".join(f"- [{'x' if g['ok'] else ' '}] {g['name']} ({g['detail']})" for g in result["gate"])
    return (
        f"## {f['id']}: {f['title']}\n\n"
        f"Priority {f['priority']}, severity {f['severity']}, owner {f['owner']}, due in {f['sla_hours']} hours.\n\n"
        f"Impact: {f['impact']}\n\nInterim mitigation: {f['interim']}\n\nFix: {f['mitigation']}\n\n"
        f"Evidence:\n{gate}\n\n```diff\n{result['diff']}```\n"
    )


def review(finding_id, version, config, decision, reviewer, comment):
    result = evaluate(finding_id, version, config)
    problems = []
    if not reviewer.strip():
        problems.append("name the reviewer")
    if decision == "approve" and version == "before":
        problems.append("there is no change to approve")
    if decision == "approve" and not result["mergeable"]:
        problems += [f"gate failed: {g['name']}" for g in result["gate"] if not g["ok"]]
    if decision == "request_changes" and not comment.strip():
        problems.append("say what needs to change")
    status = "refused" if problems else "approved, ready to merge" if decision == "approve" else "changes requested"
    return {"status": status, "problems": problems, "reviewer": reviewer.strip(), "comment": comment.strip()}


def tooling(config, version="before", today=None):
    findings = [x for f in FINDINGS for x in scanner.report(source(f["module"], version), f["module"], config, today)]
    enabled = config.get("enabled", list(scanner.RULES))
    tp = fp = fn = 0
    cases = []
    for name, code, want in corpus.CASES:
        got = [x["rule"] for x in scanner.scan(code) if x["rule"] in enabled]
        tp += len(set(got) & set(want))
        fp += len(set(got) - set(want))
        fn += len(set(want) - set(got))
        cases.append({"name": name, "expected": want, "got": got, "ok": sorted(got) == sorted(want)})
    score = {"caught": tp, "false_alarms": fp, "missed": fn}
    return {"findings": findings, "problems": scanner.validate(config, today), "score": score, "cases": cases}
