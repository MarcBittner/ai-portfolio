from __future__ import annotations

import hashlib

from appsec_orch.data import ENTRYPOINTS, RAW, TRUTH

SEV = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}
SEMGREP_SEV = {"ERROR": "high", "WARNING": "medium", "INFO": "info"}
CATEGORY = {
    "python.fastapi.ssrf.requests-user-url": "ssrf", "python.requests.audit.ssrf-taint": "ssrf",
    "python.sqlalchemy.sqli.text-fstring": "sqli", "python.jwt.none-algorithm-accepted": "jwt-alg",
    "javascript.react.dangerouslysetinnerhtml": "xss", "python.lang.assert-used": "assert",
    "CKV_K8S_20": "priv-esc", "CKV_K8S_14": "latest-tag", "CKV_K8S_21": "no-netpol",
    "CKV_AWS_IAM_1": "iam-wildcard", "CKV_AWS_79": "imds-v2", "aws-access-key": "secret", "generic-api-key": "secret",
}
FIX = {
    "ssrf": "Resolve the callback host and reject private, link-local and metadata ranges; allow-list partner domains.",
    "sqli": "Bind the account filter as a parameter instead of interpolating it into text().",
    "jwt-alg": "Pin algorithms=['RS256'] in jwt.decode and reject the header's alg.",
    "xss": "Keep DOMPurify at the sink; add a lint rule so the suppression is explicit.",
    "priv-esc": "Set securityContext.allowPrivilegeEscalation=false and runAsNonRoot=true.",
    "latest-tag": "Pin the image by digest in the Helm values.",
    "no-netpol": "Add a default-deny NetworkPolicy to the payments namespace, then allow named flows.",
    "iam-wildcard": "Scope the IRSA policy to the ledger bucket ARN and the two actions the service calls.",
    "imds-v2": "Set http_tokens=required and http_put_response_hop_limit=1 on the node launch template.",
    "secret": "Rotate the credential, move it to the secret store, add the pattern to the pre-commit hook.",
}


def _fp(tool: str, path: str, line: int, cat: str) -> str:
    return hashlib.sha1(f"{path}:{line}:{cat}".encode()).hexdigest()[:8]  # noqa: S324 - id, not security


def normalize() -> list[dict]:
    out: list[dict] = []
    for r in RAW["semgrep"]["results"]:
        cat = CATEGORY[r["check_id"]]
        out.append({"tool": "semgrep", "rule": r["check_id"], "path": r["path"], "line": r["start"]["line"],
                    "category": cat, "severity": SEMGREP_SEV[r["extra"]["severity"]], "title": r["extra"]["message"]})
    for res in RAW["trivy"]["Results"]:
        for v in res["Vulnerabilities"]:
            out.append({"tool": "trivy", "rule": v["VulnerabilityID"], "path": res["Target"], "line": 0,
                        "category": v["VulnerabilityID"], "severity": v["Severity"].lower(),
                        "title": f'{v["PkgName"]} {v["InstalledVersion"]}'
                                 + (f' (fixed in {v["FixedVersion"]})' if v["FixedVersion"] else " (no fix yet)"),
                        "dev": v.get("Dev", False), "nofix": v.get("NoFix", False), "fixed_in": v["FixedVersion"]})
    for g in RAW["gitleaks"]:
        out.append({"tool": "gitleaks", "rule": g["RuleID"], "path": g["File"], "line": g["StartLine"],
                    "category": "secret", "severity": "high", "title": f'possible secret {g["Match"][:16]}...'})
    for c in RAW["checkov"]["failed_checks"]:
        out.append({"tool": "checkov", "rule": c["check_id"], "path": c["file_path"], "line": c["file_line_range"][0],
                    "category": CATEGORY[c["check_id"]], "severity": "medium" if "K8S_14" in c["check_id"] else "high",
                    "title": c["check_name"]})
    return out


def dedupe(items: list[dict]) -> list[dict]:
    merged: dict[tuple, dict] = {}
    for it in items:
        key = (it["path"], it["line"], it["category"])
        if key in merged:
            m = merged[key]
            m["tools"].append(it["tool"])
            m["rules"].append(it["rule"])
            if SEV[it["severity"]] > SEV[m["severity"]]:
                m["severity"] = it["severity"]
        else:
            merged[key] = {**it, "tools": [it["tool"]], "rules": [it["rule"]]}
    res = []
    for key, m in merged.items():
        m["id"] = "F-" + _fp(m["tool"], *key)
        m.pop("tool")
        m.pop("rule")
        res.append(m)
    return res


def triage(f: dict) -> dict:
    """Rule-based verdict with the reason; the model only phrases it afterwards."""
    cat, path = f["category"], f["path"]
    why = []
    status = "open"
    if path.startswith("tests/"):
        status, why = "suppressed", ["test-only file, never deployed"]
    elif f.get("dev"):
        status, why = "suppressed", ["dev-only dependency, not in the shipped image"]
    elif f.get("nofix"):
        status, why = "tracked", ["no fixed version exists; watch upstream, no page"]
    elif cat == "xss" and "DOMPurify" in ENTRYPOINTS.get(path, ""):
        status, why = "suppressed", ["input is sanitized with DOMPurify before the sink"]
    elif cat == "secret" and path == ".env.example":
        status, why = "suppressed", ["documented placeholder in an example file"]
    score = SEV[f["severity"]] * 10
    reach = ENTRYPOINTS.get(path)
    if status == "open":
        if reach:
            score += 8
            why.append(f"reachable: {reach}")
            if "unauthenticated" in reach:
                score += 6
                why.append("no auth in front of it")
        if f.get("fixed_in"):
            why.append(f"upgrade to {f['fixed_in']} fixes it")
        if len(f["tools"]) > 1:
            score += 3
            why.append(f"{len(f['tools'])} rules agree: {', '.join(f['rules'])}")
    f.update(status=status, score=score if status == "open" else 0, reasons=why, fix=FIX.get(cat, f"Upgrade the package ({f['title']})."))
    return f


def run_pipeline() -> dict:
    raw = normalize()
    merged = dedupe(raw)
    findings = [triage(f) for f in merged]
    findings.sort(key=lambda f: (-f["score"], f["id"]))
    return {"raw": raw, "findings": findings}


def evaluate_findings(findings: list[dict]) -> dict:
    """Scored against TRUTH. An 'open' finding is a page to an engineer."""
    tp = fp = missed = 0
    for f in findings:
        verdict = TRUTH[(f["path"], f["line"], f["category"])][0]
        if f["status"] == "open":
            if verdict == "tp":
                tp += 1
            else:
                fp += 1
        elif verdict == "tp":
            missed += 1
    return {"open": tp + fp, "true_positives": tp, "false_alarms": fp, "missed": missed,
            "precision": round(tp / (tp + fp), 3) if tp + fp else 0.0,
            "recall": round(tp / (tp + missed), 3) if tp + missed else 0.0}


def naive_baseline(raw: list[dict]) -> dict:
    """What an engineer sees without orchestration: every raw tool line is a page."""
    tp = fp = 0
    for r in raw:
        if TRUTH[(r["path"], r["line"], r["category"])][0] == "tp":
            tp += 1
        else:
            fp += 1
    return {"open": tp + fp, "true_positives": tp, "false_alarms": fp, "missed": 0,
            "precision": round(tp / (tp + fp), 3), "recall": 1.0}
