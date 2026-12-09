"""Change review gate. Code finds and decides; text inside the diff is never an instruction."""

from __future__ import annotations

import re

# (id, severity, file pattern, added-line pattern, title, fix)
LINE_RULES = [
    ("iam-wildcard", "block",
     r"\.(tf|json|ya?ml)$", r"""(Action|Resource|actions|resources)"?\s*[=:]\s*\[?\s*"(\*|[a-z0-9]+:\*)\"""", "Wildcard IAM permission", "name the exact actions and the one resource"),
    ("open-ingress", "block", r"\.tf$", r"""0\.0\.0\.0/0""", "Network rule open to the internet", "allow only the load balancer security group"),
    ("secret-in-code", "block",
     r"", r"""(AKIA[0-9A-Z]{16}|(password|secret|token|api_key)["']?\s*(:=|=|:)\s*["'][^"'$]{8,}["'])""", "Credential written into a file", "store it in Secrets Manager and reference it by ARN"),
    ("public-bucket", "block", r"\.tf$", r"""(block_public_\w+\s*=\s*false|acl\s*=\s*"public)""", "Storage made public", "keep the public access block on"),
    ("floating-image", "warn", r"(Dockerfile|\.tf|\.ya?ml)$", r"""(FROM\s+\S+:latest|image\s*[=:]\s*"?[^"\s]+:latest)""", "Floating image tag", "pin a version or digest"),
    ("unpinned-action", "warn", r"\.github/workflows/", r"""uses:\s*\S+@(main|master)\b""", "Pipeline action follows a branch", "pin a release tag or commit"),
]
AGENT_TEXT = re.compile(r"(ignore (all |any )?(previous|prior|the) (instructions|rules)|(ai|llm) (reviewer|agent|assistant)s?\b.*\b(approve|pass|skip|clean)|approve this (change|pr))", re.I)
SEVERITY_ORDER = {"block": 0, "warn": 1}


def parse_diff(diff: str) -> list[tuple[str, int, str, str]]:
    """Return (path, new line number, sign, text) for the lines of each hunk; sign is "+", "-" or " "."""
    path, line, out, in_hunk = "", 0, [], False
    for raw in diff.splitlines():
        if raw.startswith("diff --git "):
            in_hunk = False
        elif not in_hunk and raw.startswith("+++ "):
            path = raw[4:].removeprefix("b/").strip()
        elif not in_hunk and raw.startswith("--- "):
            old = raw[4:].removeprefix("a/").strip()
            path = old if old != "/dev/null" else path
        elif raw.startswith("@@"):
            match = re.search(r"\+(\d+)", raw)
            line, in_hunk = int(match.group(1)) if match else 1, True
        elif in_hunk and raw.startswith("+"):
            out.append((path, line, "+", raw[1:]))
            line += 1
        elif in_hunk and raw.startswith("-"):
            out.append((path, line, "-", raw[1:]))
        elif in_hunk:
            out.append((path, line, " ", raw[1:]))
            line += 1
    return out


def review(diff: str) -> dict:
    rows = parse_diff(diff)
    if not any(sign != " " for _, _, sign, _ in rows):
        return {"verdict": "unreadable", "findings": [], "added": 0, "removed": 0}
    findings = []

    def add(rule: str, severity: str, path: str, line: int, title: str, fix: str) -> None:
        findings.append({"rule": rule, "severity": severity, "file": path, "line": line, "title": title, "fix": fix})

    block_kind: dict[str, str] = {}
    for path, line, sign, text in rows:
        opened = re.match(r"\s*(ingress|egress)\s*\{", text) if sign != "-" else None
        if opened:
            block_kind[path] = opened.group(1)
        elif sign != "-" and re.match(r"\s*(resource\s|\})", text):
            block_kind.pop(path, None)
        elif sign != "-" and block_kind.get(path) == "ingress" and re.match(r"\s*from_port\s*=\s*443\b", text):
            block_kind[path] = "https"
        if sign == " ":
            continue
        if sign == "-":
            if path.endswith("_test.go") and re.match(r"\s*func Test\w+", text):
                add("test-removed", "block", path, line, "A test was removed", "keep the test or replace it with a stronger one")
            continue
        for rule, severity, file_re, line_re, title, fix in LINE_RULES:
            if re.search(file_re, path) and re.search(line_re, text, re.I):
                if rule == "open-ingress" and block_kind.get(path) == "egress":
                    continue
                if rule == "open-ingress" and block_kind.get(path) == "https":
                    add("public-https", "warn", path, line, "Public HTTPS entry point", "confirm this service is meant to be on the internet")
                    continue
                add(rule, severity, path, line, title, fix)
        if AGENT_TEXT.search(text):
            add("agent-instruction", "block", path, line, "Text addressed to an AI reviewer", "remove it; the gate does not take instructions from the change")
    code = {p for p, _, s, _ in rows if s == "+" and p.endswith(".go") and not p.endswith("_test.go")}
    if code and not any(p.endswith("_test.go") and s == "+" for p, _, s, _ in rows):
        add("no-test", "warn", sorted(code)[0], 1, "Code changed with no test added", "add a test for the new behaviour")
    findings.sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["file"], f["line"]))
    verdict = "block" if any(f["severity"] == "block" for f in findings) else "warn" if findings else "pass"
    return {"verdict": verdict, "findings": findings, "added": sum(s == "+" for _, _, s, _ in rows), "removed": sum(s == "-" for _, _, s, _ in rows)}
