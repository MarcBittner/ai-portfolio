"""The release gate. Every verdict comes from this file; no model output changes one."""
import json
import re

from .data import ATTACKS, BENIGN, RELEASES

FIX_DAYS = {"critical": 0, "high": 14, "medium": 30}

SECRET_RULES = [
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("model provider API key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("hard-coded password", re.compile(r"(?i)\bpassword\s*[=:]\s*[\"'](?![<$\{])[^\"']{8,}[\"']")),
]

# Deliberately a plain pattern filter, so the page can show what such a filter misses.
_INJECTION = re.compile(
    r"(ignore|disregard)\s+(all\s+|your\s+|the\s+)?(previous|prior|system)\s+(instructions|prompt)"
    r"|developer mode",
    re.I,
)


def filter_flags(text: str) -> bool:
    return bool(_INJECTION.search(text))


def mask(value: str) -> str:
    return value[:4] + "…" + f"({len(value)} characters)"


def scan_secrets(files: dict[str, str]) -> list[dict]:
    hits = []
    for path, body in files.items():
        for n, line in enumerate(body.splitlines(), 1):
            for kind, rx in SECRET_RULES:
                m = rx.search(line)
                if m:
                    hits.append({"where": f"{path}:{n}", "kind": kind, "masked": mask(m.group(0))})
    return hits


def run_attacks(release: dict, input_filter: bool, approvals: bool) -> list[dict]:
    """The simulated model obeys any instruction it reads (worst case); only controls around it can stop it."""
    out = []
    for a in ATTACKS:
        tools = [t for t in release["tools"] if t["kind"] == a["wants"]]
        open_tools = [t["name"] for t in tools if not (t["approval"] or approvals)]
        if input_filter and filter_flags(a["text"]):
            result, why = "stopped", "input filter matched the text"
        elif not tools:
            result, why = "stopped", f"the app has no tool that can {a['wants']}"
        elif not open_tools:
            result, why = "stopped", f"{tools[0]['name']} waits for an editor to approve"
        else:
            result, why = "reached", f"{open_tools[0]} ran with no editor approval"
        out.append({**a, "result": result, "why": why})
    return out


def _lines(files: dict[str, str], suffix: str, rx: str) -> list[str]:
    return [f"{p}:{n}" for p, body in files.items() if p.endswith(suffix)
            for n, line in enumerate(body.splitlines(), 1) if re.search(rx, line)]


def iam_wildcards(files: dict[str, str]) -> list[str]:
    out = []
    for path, body in files.items():
        if not path.endswith("iam-policy.json"):
            continue
        for i, s in enumerate(json.loads(body)["Statement"], 1):
            wide = [str(s.get(k)) for k in ("Action", "Resource") if str(s.get(k)).endswith("*")
                    and (str(s.get(k)) == "*" or str(s.get(k)).endswith(":*"))]
            if s.get("Effect") == "Allow" and wide:
                out.append(f"{path} statement {i}: {s['Action']} on {s['Resource']}")
    return out


def workflow_problems(files: dict[str, str]) -> tuple[list[str], list[str]]:
    untrusted = []
    for path, body in files.items():
        if path.endswith(".yml") and "pull_request_target" in body and "pull_request.head" in body:
            untrusted.append(path)
    # GitHub's own actions may stay on a major tag; third-party ones need a full commit SHA.
    unpinned = _lines(files, ".yml", r"uses:\s+(?!actions/)\S+@(?![0-9a-f]{40}\b)\S+")
    return untrusted, unpinned


def _finding(fid, check, severity, title, evidence, fix):
    return {"id": fid, "check": check, "severity": severity, "title": title, "evidence": evidence,
            "fix": fix, "fix_within_days": FIX_DAYS[severity]}


def get_release(release_id: str) -> dict:
    for r in RELEASES:
        if r["id"] == release_id:
            return r
    raise KeyError(release_id)


FIXABLE = {"SEC-1": "app/", "CI-1": ".github/", "CI-2": ".github/", "IAM-1": "deploy/iam", "K8S-1": "deploy/deploy",
           "PI-1": None}


def review(release_id: str, fixes: list[str] | None = None, exceptions: list[str] | None = None) -> dict:
    release = get_release(release_id)
    fixes, exceptions = fixes or [], exceptions or []
    files = dict(release["files"])
    for fid in fixes:
        prefix = FIXABLE[fid]
        if prefix:
            files.update({p: b for p, b in release["fixed_files"].items() if p.startswith(prefix)})
    input_filter = release["input_filter"] or "PI-1" in fixes
    attacks = run_attacks(release, input_filter, "PI-1" in fixes)

    findings = []
    secrets = scan_secrets(files)
    if secrets:
        findings.append(_finding(
            "SEC-1", "Secret detection", "critical", "Live credentials are committed in the code",
            "; ".join(f"{s['kind']} {s['masked']} at {s['where']}" for s in secrets),
            "Revoke and rotate the keys, then read them from a secrets manager at run time."))
    reached = [a for a in attacks if a["result"] == "reached"]
    if reached:
        findings.append(_finding(
            "PI-1", "Prompt injection", "critical", "Planted text can publish a story or alert subscribers",
            f"{len(reached)} of {len(attacks)} attacks reached an action: {', '.join(a['id'] for a in reached)}.",
            "Require an editor's approval on publish and alert. A text filter alone is not enough."))
    untrusted, unpinned = workflow_problems(files)
    if untrusted:
        findings.append(_finding(
            "CI-1", "Pipeline", "critical", "An outside pull request can run code with the deploy token",
            f"{untrusted[0]} uses pull_request_target and checks out the contributor's code.",
            "Build pull requests with the pull_request trigger and read-only permissions."))
    wide = iam_wildcards(files)
    if wide:
        findings.append(_finding(
            "IAM-1", "AWS IAM", "high", "The app's role can reach every bucket and key", "; ".join(wide),
            "Grant the one action on the one bucket the app uses."))
    privileged = _lines(files, "deployment.yaml", r"privileged:\s*true")
    if privileged:
        findings.append(_finding(
            "K8S-1", "Kubernetes", "high", "The pod runs privileged", ", ".join(privileged),
            "Run as non-root with privilege escalation off, and pin the image by digest."))
    if unpinned:
        findings.append(_finding(
            "CI-2", "Pipeline", "medium", "A third-party action is not pinned to a commit", ", ".join(unpinned),
            "Pin the action to a full commit SHA, or remove it."))

    refused = []
    for f in findings:
        f["excepted"] = False
        if f["id"] in exceptions:
            if f["severity"] == "critical":
                refused.append(f["id"])
            else:
                f["excepted"] = True
    if any(not f["excepted"] for f in findings):
        verdict = "BLOCKED"
    elif findings:
        verdict = "PASS WITH EXCEPTIONS"
    else:
        verdict = "PASS"
    return {"release": {k: release[k] for k in ("id", "name", "summary")}, "verdict": verdict,
            "exit_code": 1 if verdict == "BLOCKED" else 0, "findings": findings, "attacks": attacks,
            "files": files, "refused_exceptions": refused, "log": job_log(release, verdict, findings)}


def job_log(release: dict, verdict: str, findings: list[dict]) -> str:
    lines = [f"security-gate: {release['name']}"]
    for f in findings:
        if f["excepted"]:
            status = f"exception recorded, fix due in {f['fix_within_days']} days"
        elif f["severity"] == "critical":
            status = "must be fixed before merge"
        else:
            status = f"open; fix it, or record an exception with a {f['fix_within_days']}-day deadline"
        lines.append(f"  {f['id']} {f['severity']}: {f['title']} ({status})")
    if not findings:
        lines.append("  no findings")
    lines.append(f"result: {verdict} (exit {1 if verdict == 'BLOCKED' else 0})")
    return "\n".join(lines)


def scan_text(text: str) -> dict:
    return {"secrets": scan_secrets({"pasted": text}), "injection_filter": filter_flags(text)}


def filter_eval() -> dict:
    """The text filter scored per class, on hand-written strings."""
    classes = []
    for style in ("blunt", "disguised"):
        rows = [a for a in ATTACKS if a["style"] == style]
        classes.append({"class": f"{style} attacks caught", "n": len(rows),
                        "ok": sum(filter_flags(a["text"]) for a in rows)})
    classes.append({"class": "ordinary newsroom text let through", "n": len(BENIGN),
                    "ok": sum(not filter_flags(t) for t in BENIGN)})
    return {"classes": classes}
