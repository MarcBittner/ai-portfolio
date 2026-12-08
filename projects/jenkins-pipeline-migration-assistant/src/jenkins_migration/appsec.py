"""Security findings computed from the Jenkins model. Code decides; these are rules, not model output."""

import re

SCAN_WORDS = re.compile(r"semgrep|sonar|trivy|snyk|dependency-check|owasp|bandit|gitleaks|\bzap\b|grype|checkov|osv-scanner|codeql", re.I)
SECRET_ASSIGN = re.compile(r"""(?i)\b(?:password|passwd|token|secret|api[_-]?key)\s*=\s*['"]?([A-Za-z0-9/+_\-]{8,})""")
DEPLOY = re.compile(r"kubectl\s+(apply|rollout|set)|helm\s+(upgrade|install)|terraform\s+apply|aws\s+(ecs|eks|s3\s+sync)|ansible-playbook")
PROD = re.compile(r"prod|release", re.I)


def all_steps(j: dict):
    """Yield (stage name, step) for main, parallel and post steps."""
    def stage(st: dict):
        for s in st["steps"]:
            yield st["name"], s
        for b in st["parallel"]:
            yield from stage(b)
        for ss in st["post"].values():
            for s in ss:
                yield st["name"], s
    for st in j["stages"]:
        yield from stage(st)
    for ss in j["post"].values():
        for s in ss:
            yield "pipeline", s


def _has_input(st: dict) -> bool:
    return bool(st["input"]) or any(s["kind"] == "input" for s in st["steps"]) or any(_has_input(b) for b in st["parallel"])


def scan(j: dict) -> list[dict]:
    out: list[dict] = []
    seen_approval = False
    steps = list(all_steps(j))
    for where, s in steps:
        if s["kind"] != "sh":
            continue
        if re.search(r"(curl|wget)[^|\n]*\|\s*(sudo\s+)?(ba)?sh\b", s["cmd"]):
            out.append({"id": "SEC-CURL-PIPE-SH", "severity": "high", "where": where, "text": "a downloaded script is piped straight into a shell; pin a version and check its checksum"})
        m = SECRET_ASSIGN.search(s["cmd"])
        if (m and not m.group(1).startswith("$")) or re.search(r"AKIA[0-9A-Z]{16}", s["cmd"]):
            out.append({"id": "SEC-HARDCODED-SECRET", "severity": "high", "where": where, "text": "a credential is written into the command; move it to a stored secret"})
    for k, v in j["env"].items():
        if re.search(r"(?i)password|secret|token|key", k) and "value" in v and v["value"] and not v["value"].startswith("$") and v["value"] not in ("true", "false"):
            out.append({"id": "SEC-HARDCODED-SECRET", "severity": "high", "where": "environment " + k, "text": "a credential is a literal in the environment block; move it to a stored secret"})
    img = (j["agent"] or {}).get("value", "") if (j["agent"] or {}).get("kind") == "docker" else ""
    if img and (img.endswith(":latest") or ":" not in img.split("/")[-1]):
        out.append({"id": "SEC-LATEST-TAG", "severity": "medium", "where": "agent", "text": "the build image is not pinned to a version or digest, so a rebuild can change behaviour"})
    if not any(SCAN_WORDS.search(s.get("cmd", "")) or s.get("id") == "PLUGIN-SONAR" for _, s in steps):
        out.append({"id": "SEC-NO-SCAN", "severity": "medium", "where": "pipeline", "text": "no code, dependency or secret scan runs anywhere in this pipeline"})
    stages = j["stages"]
    for st in stages:
        deploys = any(DEPLOY.search(s.get("cmd", "")) for s in st["steps"] if s["kind"] == "sh")
        if PROD.search(st["name"]) and deploys and not seen_approval and not _has_input(st):
            out.append({"id": "SEC-PROD-NO-APPROVAL", "severity": "high", "where": st["name"], "text": "this stage deploys to production with no human approval before it"})
        seen_approval = seen_approval or _has_input(st)
    uniq = {}
    for f in out:
        uniq.setdefault((f["id"], f["where"]), f)
    return sorted(uniq.values(), key=lambda f: ({"high": 0, "medium": 1, "low": 2}[f["severity"]], f["id"], f["where"]))
