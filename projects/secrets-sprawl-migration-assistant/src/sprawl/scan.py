"""Secret detection. Values never leave this module unmasked except through `Finding.value`, which the API drops."""
from __future__ import annotations

import base64
import binascii
import hashlib
import math
import re
from dataclasses import dataclass, field

VALUE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("stripe_live", re.compile(r"\b[sr]k_live_[A-Za-z0-9]{16,}\b")),
    ("stripe_test", re.compile(r"\b[sr]k_test_[A-Za-z0-9]{16,}\b")),
    ("slack_token", re.compile(r"\bxox[bpas]-[A-Za-z0-9-]{16,}")),
    ("webhook_secret", re.compile(r"\bwhsec_[A-Za-z0-9]{12,}")),
    ("mail_api_key", re.compile(r"\bSG\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]
DB_URL = re.compile(r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://([^\s:/@]+):([^\s@/]+)@")
KEY_LINE = re.compile(
    r"""^\s*(?:-\s*)?["']?([A-Za-z0-9_.-]*(?:SECRET|PASSWORD|PASSWD|TOKEN|API_?KEY|PRIVATE_?KEY|ACCESS_?KEY)[A-Za-z0-9_.-]*)["']?\s*[:=]\s*["']?([^\s"'#,;]+)""",
    re.IGNORECASE)
LHS = re.compile(r"^\s*(?:-\s*)?(?:export\s+)?([A-Za-z_][A-Za-z0-9_.-]*)\s*[:=]")
CLI_FLAG = re.compile(r"--requirepass\s+(\S+)")
PLACEHOLDER = re.compile(
    r"changeme|example|your[-_]|<[^>]*>|\$\{|\{\{|%\(|xxx|\*\*\*|^null$|^none$|^true$|^false$|process\.env|os\.environ|^\$[A-Z_]+$",
    re.IGNORECASE)
WORD_PASSWORDS = {"pass", "password", "secret", "postgres", "root", "admin", "user"}

KIND_BY_KEY = [
    (re.compile(r"^AWS_"), "aws_secret_key"),
    (re.compile(r"JWT|SESSION|COOKIE|SIGNING|WEBHOOK"), "signing_secret"),
    (re.compile(r"PASSWORD|PASSWD"), "password"),
    (re.compile(r"PRIVATE_?KEY"), "private_key"),
    (re.compile(r"TOKEN"), "api_token"),
    (re.compile(r"API_?KEY|ACCESS_?KEY"), "api_key"),
    (re.compile(r"SECRET"), "signing_secret"),
]


@dataclass
class Finding:
    id: str
    file: str
    line: int
    key: str
    kind: str
    env: str
    env_assumed: bool
    fp: str
    masked: str
    source: str
    tracked: bool
    value: str = field(repr=False, default="")
    cleartext_ref: bool = False

    def public(self) -> dict:
        return {k: getattr(self, k) for k in (
            "id", "file", "line", "key", "kind", "env", "env_assumed", "fp", "masked", "source", "tracked")}


def fingerprint(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:8]


def mask(value: str) -> str:
    if "-----BEGIN" in value:
        return "private key block"
    return f"{value[:2]}…{value[-1:]} ({len(value)} chars)"


def entropy(s: str) -> float:
    if not s:
        return 0.0
    return -sum(c / len(s) * math.log2(c / len(s)) for c in (s.count(ch) for ch in set(s)))


def infer_env(path: str) -> tuple[str, bool]:
    p = path.lower()
    for env, pat in (("prod", r"prod"), ("staging", r"stag|stg"), ("dev", r"dev|local|compose|\.env\.test")):
        if re.search(pat, p):
            return env, False
    if "workflows" in p and re.search(r"deploy|release", p):
        return "prod", False
    return "prod", True


def _kind_from_key(key: str) -> str:
    up = key.upper()
    for pat, kind in KIND_BY_KEY:
        if pat.search(up):
            return kind
    return "api_token"


def _usable(value: str, *, strict: bool = True) -> bool:
    if len(value) < 8 or PLACEHOLDER.search(value) or value.lower() in WORD_PASSWORDS:
        return False
    return not strict or entropy(value) >= 3.0


def norm_key(key: str) -> str:
    if key.isupper() or "_" in key:
        return key.upper().replace("-", "_").replace(".", "_")
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", key).upper()


def _make(path: str, line: int, key: str, kind: str, value: str, source: str, tracked: bool,
          env: tuple[str, bool] | None = None) -> Finding:
    key = norm_key(key)
    e, assumed = env or infer_env(path)
    fp = fingerprint(value)
    return Finding(hashlib.sha1(f"{path}:{line}:{key}".encode()).hexdigest()[:6], path, line, key, kind, e, assumed, fp,
                   mask(value), source, tracked, value)


def _k8s_secret(path: str, text: str, tracked: bool) -> list[Finding]:
    if not re.search(r"^kind:\s*Secret\b", text, re.M):
        return []
    out, in_data = [], False
    for n, raw in enumerate(text.splitlines(), 1):
        if re.match(r"^data:\s*$", raw):
            in_data = True
            continue
        m = re.match(r"^\s+([A-Za-z0-9_.-]+):\s*(\S+)\s*$", raw)
        if in_data and m:
            try:
                val = base64.b64decode(m.group(2), validate=True).decode()
            except (binascii.Error, UnicodeDecodeError):
                continue
            if len(val) >= 4 and not PLACEHOLDER.search(val):
                kind = next((k for k, p in VALUE_PATTERNS if p.search(val)), None) or _kind_from_key(m.group(1))
                out.append(_make(path, n, m.group(1), kind, val, "k8s secret (base64)", tracked))
        elif in_data and raw and not raw.startswith(" "):
            in_data = False
    return out


def scan_text(path: str, text: str, *, tracked: bool = True, source: str = "repo file",
              env: tuple[str, bool] | None = None) -> list[Finding]:
    out = _k8s_secret(path, text, tracked)
    seen = {(f.line) for f in out}
    for n, raw in enumerate(text.splitlines(), 1):
        if n in seen:
            continue
        m = DB_URL.search(raw)
        if m and _usable(m.group(2), strict=False):
            lhs = LHS.match(raw)
            out.append(_make(path, n, lhs.group(1) if lhs else "DATABASE_URL", "db_url", m.group(2), source, tracked, env))
            continue
        flag = CLI_FLAG.search(raw)
        if flag and _usable(flag.group(1), strict=False):
            out.append(_make(path, n, "REDIS_PASSWORD", "password", flag.group(1), source, tracked, env))
            continue
        kv = KEY_LINE.match(raw)
        if kv:
            key, val = kv.group(1), kv.group(2)
            if _usable(val, strict=False) and (entropy(val) >= 3.0 or any(p.search(val) for _, p in VALUE_PATTERNS)):
                kind = next((k for k, p in VALUE_PATTERNS if p.search(val)), None) or _kind_from_key(key)
                out.append(_make(path, n, key, kind, val, source, tracked, env))
                continue
        for kind, pat in VALUE_PATTERNS:
            hit = pat.search(raw)
            if hit and not PLACEHOLDER.search(hit.group(0)):
                lhs = LHS.match(raw)
                key = lhs.group(1) if lhs else ("SSH_PRIVATE_KEY" if kind == "private_key" else kind.upper())
                out.append(_make(path, n, key, kind, hit.group(0), source, tracked, env))
                break
    return out


def scan_customer(c: dict) -> dict[str, list[Finding]]:
    tracked = set(c["tracked"])
    repo = [f for p, t in c["files"].items() for f in scan_text(p, t, tracked=p in tracked)]
    hist = [f for h in c["history"] if h["action"] == "add"
            for f in scan_text(f"{h['path']}@{h['sha']}", h["text"], tracked=True, source="git history",
                               env=infer_env(h["path"]))]
    d = c["env_dump"]
    runtime = scan_text(d["label"], d["text"], tracked=False, source="runtime environment", env=(d["env"], False))
    return {"repo": repo, "history": hist, "runtime": runtime}
