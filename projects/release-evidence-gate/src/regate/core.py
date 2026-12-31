"""The gate. Plain rules: no model, no network, nothing stored."""

import hashlib
import json
import re

from regate.data import CHECKS, RELEASES

ENVS = {"test": "Test", "prod": "Production"}
ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
MAX_DAYS = {"critical": 7, "high": 30, "medium": 90, "low": 180}
MAX_REPORT = 200_000
MAX_RESULTS = 200
TOOLS = (
    ("secrets", ("gitleaks", "trufflehog", "secret")),
    ("iac", ("checkov", "tfsec", "kics", "terrascan")),
    ("dast", ("zap", "burp", "nuclei")),
    ("sca", ("trivy", "grype", "snyk", "dependency", "osv")),
    ("sast", ("semgrep", "codeql", "sonar", "bandit")),
)
# NIST SP 800-218 (SSDF) practices. A starting map, not an audit result.
SSDF = {
    "sast": "PW.7 review and analyse code",
    "sca": "RV.1 identify vulnerabilities",
    "secrets": "PS.1 protect code from unauthorised access",
    "iac": "PW.9 secure settings by default",
    "dast": "PW.8 test executable code",
    "sbom": "PS.3 archive and protect each release",
    "signature": "PS.2 verify release integrity",
}


class BadInput(ValueError):
    pass


def required(kind: str, env: str) -> list[str]:
    need = ["sast", "sca", "secrets"] + (["iac"] if kind == "infra" else [])
    if env == "prod":
        need += ["sbom", "signature"] + ([] if kind == "infra" else ["dast"])
    return need


def _clip(value, n=200) -> str:
    return " ".join(str(value).split())[:n]


def read_sarif(text: str) -> tuple[list[str], list[dict]]:
    """Checks the report stands for, and its findings."""
    if len(text) > MAX_REPORT:
        raise BadInput("report is larger than 200 KB")
    try:
        doc = json.loads(text)
        runs = doc["runs"]
        ran, found = [], []
        for run in runs:
            driver = run["tool"]["driver"]
            tool = _clip(driver["name"], 60)
            check = next((c for c, names in TOOLS if any(n in tool.lower() for n in names)), "sast")
            ran.append(check)
            rules = {r.get("id"): r for r in driver.get("rules", [])}
            for res in run.get("results", []):
                if len(found) >= MAX_RESULTS:
                    raise BadInput(f"report has more than {MAX_RESULTS} results")
                rid = _clip(res.get("ruleId", "rule"), 80)
                rule = rules.get(res.get("ruleId"), {})
                loc = (res.get("locations") or [{}])[0].get("physicalLocation", {})
                where = _clip(loc.get("artifactLocation", {}).get("uri", "not given"))
                line = loc.get("region", {}).get("startLine")
                found.append({
                    "check": check,
                    "severity": "critical" if check == "secrets" else _severity(res, rule),
                    "title": _clip(res.get("message", {}).get("text") or rid),
                    "where": f"{where}:{int(line)}" if line else where,
                    "fix": f"See rule {rid} in {tool}",
                    "old_exception": None,
                })
    except BadInput:
        raise
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError, OverflowError) as e:
        raise BadInput("not a SARIF report: it needs runs[].tool.driver.name and runs[].results[]") from e
    if not ran:
        raise BadInput("the report has no runs")
    return ran, found


def _severity(res: dict, rule: dict) -> str:
    score = (res.get("properties") or {}).get("security-severity") or (rule.get("properties") or {}).get("security-severity")
    if score is not None:
        n = float(score)
        return "critical" if n >= 9 else "high" if n >= 7 else "medium" if n >= 4 else "low"
    level = res.get("level") or (rule.get("defaultConfiguration") or {}).get("level") or "warning"
    return {"error": "high", "warning": "medium"}.get(level, "low")


def judge_exception(finding: dict, exc: dict, author: str) -> str | None:
    """None when the exception counts, else why it does not."""
    if finding["check"] == "secrets":
        return "A leaked secret cannot be excepted. Rotate it."
    approver = _clip(exc.get("approver", ""), 60)
    if not approver:
        return "An exception needs a named approver."
    if re.sub(r"\W", "", approver).lower() == re.sub(r"\W", "", author).lower():
        return f"{author} wrote this release and cannot approve its exception."
    if len(_clip(exc.get("reason", ""), 400)) < 20:
        return "Give a reason of at least 20 characters."
    days, limit = exc.get("days", 0), MAX_DAYS[finding["severity"]]
    if not 1 <= days <= limit:
        return f"A {finding['severity']} finding can be excepted for 1 to {limit} days."
    if exc.get("age", 0) >= days:
        return f"The exception ran out {exc['age'] - days} days ago."
    return None


def evaluate(release: str, env: str, fixed=(), exceptions=(), reports=(), today: str = "") -> dict:
    if release not in RELEASES:
        raise BadInput("unknown release")
    if env not in ENVS:
        raise BadInput("environment is test or prod")
    rel = RELEASES[release]
    ran = list(rel["ran"])
    findings = [dict(f) for f in rel["findings"]]
    for i, text in enumerate(reports, 1):
        checks, more = read_sarif(text)
        ran += checks
        findings += [{"id": f"R{i}-{n}", **f} for n, f in enumerate(more, 1)]
    given = {e.get("finding"): e for e in exceptions}
    rows, reasons = [], []
    for f in sorted(findings, key=lambda f: (ORDER[f["severity"]], f["id"])):
        blocks = f["check"] == "secrets" or f["severity"] == "critical" or (f["severity"] == "high" and env == "prod")
        exc = given.get(f["id"]) or f.pop("old_exception", None)
        f.pop("old_exception", None)
        note = ""
        if f["id"] in fixed:
            state = "fixed"
        elif exc:
            why = judge_exception(f, exc, rel["author"])
            if why is None:
                state = "excepted"
                note = f"Approved by {_clip(exc['approver'], 60)} for {exc['days']} days: {_clip(exc['reason'], 400)}"
            else:
                state = "blocks" if blocks else "noted"
                note = why
        else:
            state = "blocks" if blocks else "noted"
        if state == "blocks":
            reasons.append(f"{f['id']} {f['severity']}: {f['title']}")
        rows.append({**f, "state": state, "note": note, "can_except": f["check"] != "secrets", "max_days": MAX_DAYS[f["severity"]]})
    checks = []
    for key, label in CHECKS.items():
        need, did = key in required(rel["kind"], env), key in ran
        checks.append({"id": key, "label": label, "required": need, "ran": did, "practice": SSDF[key]})
        if need and not did:
            reasons.append(f"Missing evidence: {label}")
    out = {
        "release": release, "name": rel["name"], "env": env, "author": rel["author"],
        "decision": "HOLD" if reasons else "SHIP", "reasons": reasons, "checks": checks, "findings": rows,
    }
    out["record"] = record(out, today)
    return out


def record(out: dict, today: str) -> str:
    lines = [
        "# Release evidence record (demonstration, made-up data)",
        f"Release: {out['name']}",
        f"Target: {ENVS[out['env']]}",
        f"Date (UTC): {today}",
        f"Decision: {out['decision']}",
        "",
        "## Why it is held" if out["reasons"] else "## Nothing holds this release",
        *[f"- {r}" for r in out["reasons"]],
        "",
        "## Checks (NIST SSDF practice, a starting map only)",
    ]
    for c in out["checks"]:
        if c["required"] or c["ran"]:
            lines.append(f"- {c['label']}: {'ran' if c['ran'] else 'MISSING'}{' (required)' if c['required'] else ''} | {c['practice']}")
    lines += ["", "## Findings"]
    for f in out["findings"]:
        lines.append(f"- {f['id']} {f['severity']} [{f['state']}] {f['title']} ({f['where']})")
        if f["note"]:
            lines.append(f"  {f['note']}")
    body = "\n".join(lines)
    return f"{body}\n\nSHA-256 of the text above: {hashlib.sha256(body.encode()).hexdigest()}\n"
