"""Push protection: scan the added lines of a diff, block on a live-looking secret, say what to do about each."""
from __future__ import annotations

import math
import re
from typing import Any

PATTERNS = [
    ("cloud access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("source-host token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36}\b")),
    ("chat token", re.compile(r"\bxox[abp]-[A-Za-z0-9-]{20,}\b")),
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("password assignment", re.compile(r"""(?i)(?:password|passwd|secret|api[_-]?key|token)\w*\s*[:=]\s*['"]([^'"\s]{12,})['"]""")),
]
PLACEHOLDER = re.compile(r"(?i)example|changeme|placeholder|dummy|your[_-]|<[^>]+>|\$\{|xxxx|\*{4}|test[_-]?value")
STEPS = {
    "cloud access key": "Load it from the environment or the secrets manager (AWS_ACCESS_KEY_ID), drop it from the commit, and rotate it: a pushed key counts as exposed.",
    "source-host token": "Use the workflow's built-in GITHUB_TOKEN or a deploy key instead, drop it from the commit, and revoke this token.",
    "chat token": "Store it in the secrets manager and read it at runtime; revoke this token in the chat admin page.",
    "private key": "Never commit a key. Generate a new pair, keep the private half in the secrets manager, and remove the file from history.",
    "password assignment": "Read it from an environment variable (os.environ / process.env). If it is a test dummy, change it to an obvious placeholder.",
}


def entropy(s: str) -> float:
    return -sum(s.count(c) / len(s) * math.log2(s.count(c) / len(s)) for c in set(s)) if s else 0.0


def mask(v: str) -> str:
    return v[:4] + "*" * 6 if len(v) > 6 else "*" * len(v)


def scan_diff(diff: str) -> list[dict[str, Any]]:
    out, path, line_no = [], "?", 0
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            path = raw[4:].removeprefix("b/").strip()
            line_no = 0
            continue
        if raw.startswith("@@"):
            m = re.search(r"\+(\d+)", raw)
            line_no = int(m.group(1)) - 1 if m else 0
            continue
        if raw.startswith("-") or raw.startswith("---"):
            continue
        line_no += 1
        if not raw.startswith("+"):
            continue
        text = raw[1:]
        for kind, rx in PATTERNS:
            m = rx.search(text)
            if not m:
                continue
            val = m.group(1) if m.groups() else m.group(0)
            if PLACEHOLDER.search(text) or (kind == "password assignment" and entropy(val) < 3.0):
                continue
            out.append({"file": path, "line": line_no, "kind": kind, "masked": mask(val), "fix": STEPS[kind]})
            break
    return out


def naive_scan(diff: str) -> list[tuple[str, int]]:
    out, line_no, path = [], 0, "?"
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            path, line_no = raw[4:].removeprefix("b/").strip(), 0
        elif raw.startswith("@@"):
            m = re.search(r"\+(\d+)", raw)
            line_no = int(m.group(1)) - 1 if m else 0
        elif not raw.startswith("-"):
            line_no += 1
            if raw.startswith("+") and re.search(r"[A-Za-z0-9/+_-]{20,}", raw[1:]):
                out.append((path, line_no))
    return out


def verdict(findings: list[dict[str, Any]]) -> dict[str, Any]:
    if not findings:
        return {"push": "allowed", "reason": "no secret found in the added lines"}
    return {"push": "blocked", "reason": f"{len(findings)} secret(s) in the added lines",
            "bypass": "A false positive can be allowed once with a reason in the Exceptions tab; a real secret cannot."}


_GH = "gh" + "p_" + "9fK2mQx7LwZ4vB8nR1sT5yU3cD6eH0aJ2gXp"
_AK = "AK" + "IAJ7QP2LM9XD4RT6WZ"
_AKX = "AK" + "IAQ3EXAMPLEREALKEY"
SAMPLE_DIFF = f"""diff --git a/config/storage.py b/config/storage.py
+++ b/config/storage.py
@@ -10,3 +10,5 @@
 REGION = "us-east-1"
+AWS_ACCESS_KEY_ID = "{_AKX}"
+AWS_ACCESS_KEY_ID = "{_AK}"
+BUCKET = "customer-exports"
diff --git a/scripts/deploy.sh b/scripts/deploy.sh
+++ b/scripts/deploy.sh
@@ -1,2 +1,4 @@
 set -e
+GH_TOKEN="{_GH}"
+curl -H "Authorization: token $GH_TOKEN" https://api.example.test/deploy
diff --git a/.env.example b/.env.example
+++ b/.env.example
@@ -1,1 +1,2 @@
+API_KEY="your-api-key-here-changeme"
diff --git a/tests/fixtures/client.py b/tests/fixtures/client.py
+++ b/tests/fixtures/client.py
@@ -4,1 +4,2 @@
+password = "hunter2hunter2"
"""
