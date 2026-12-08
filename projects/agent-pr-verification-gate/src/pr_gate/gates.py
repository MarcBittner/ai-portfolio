"""Deterministic half: which suites run, what blocks, who has to look. The model never changes this result."""
from __future__ import annotations

import re
from typing import Any

from .samples import PR, File

# suite: (minutes, runner)
SUITES: dict[str, tuple[int, str]] = {
    "lint-types": (2, "linux"), "api-unit": (4, "linux"), "api-contract": (3, "linux"), "web-unit": (3, "linux"),
    "web-e2e": (14, "linux"), "mobile-unit": (5, "linux"), "mobile-device": (22, "macos"), "terraform-plan": (4, "linux"),
    "iac-policy": (1, "linux"), "k8s-dry-run": (2, "linux"), "migration-rehearsal": (9, "linux"),
}
RATE = {"linux": 0.008, "macos": 0.08}

AREAS = (
    ("api/", ("lint-types", "api-unit", "api-contract")),
    ("web/", ("lint-types", "web-unit", "web-e2e")),
    ("mobile/", ("lint-types", "mobile-unit", "mobile-device")),
    ("infra/terraform/", ("terraform-plan", "iac-policy")),
    ("deploy/k8s/", ("k8s-dry-run", "iac-policy")),
    ("db/migrations/", ("migration-rehearsal", "api-contract")),
    ("docs/", ()),
)


def is_test(path: str) -> bool:
    return "__tests__" in path or "/tests/" in path


def select(p: PR) -> list[str]:
    chosen: set[str] = set()
    for file in p.files:
        match = next((s for prefix, s in AREAS if file.path.startswith(prefix)), None)
        # an unknown path runs everything: selection must fail open
        chosen.update(SUITES if match is None else match)
        if file.path.startswith("api/auth/"):
            chosen.update(("web-e2e", "mobile-unit"))
    return [s for s in SUITES if s in chosen]


def ci_cost(suites: list[str]) -> dict[str, Any]:
    return {
        "minutes": sum(SUITES[s][0] for s in suites),
        "wall_minutes": max((SUITES[s][0] for s in suites), default=0),
        "usd": round(sum(SUITES[s][0] * RATE[SUITES[s][1]] for s in suites), 3),
    }


def _code_lines(file: File) -> list[str]:
    return [ln for ln in file.added if not ln.strip().startswith(("--", "#", "//"))]


def _hit(gate: str, why: str, file: File, line: str) -> dict[str, str]:
    return {"gate": gate, "why": why, "path": file.path, "line": line.strip()}


PERSONAL = re.compile(r"(pickup_address|dropoff_address|rider\.name|student_name|latitude|longitude|guardian_phone|date_of_birth)")
SECRET = re.compile(r"""(?i)(api_?key|secret|token|password)\w*\s*[:=]\s*["'][A-Za-z0-9_\-/+]{16,}["']""")


def blockers(p: PR) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for file in p.files:
        lines = _code_lines(file)
        for ln in lines:
            if SECRET.search(ln):
                out.append(_hit("SECRET", "credential written into the code", file, ln))
            if re.search(r"\b(log|logger|console)\.\w+\(", ln) and PERSONAL.search(ln):
                out.append(_hit("RIDER-DATA", "rider personal data written to logs", file, ln))
            if file.path.startswith("db/"):
                u = ln.upper()
                if re.search(r"CREATE (UNIQUE )?INDEX (?!CONCURRENTLY)", u):
                    out.append(_hit("PG-LOCK", "CREATE INDEX without CONCURRENTLY blocks writes on the table", file, ln))
                if re.search(r"\bDROP (TABLE|COLUMN)\b", u):
                    out.append(_hit("PG-DROP", "drops data that the running release may still read", file, ln))
                if "ADD COLUMN" in u and "NOT NULL" in u and "DEFAULT" not in u:
                    out.append(_hit("PG-NOT-NULL", "NOT NULL column with no default fails on existing rows", file, ln))
                if re.search(r"ALTER COLUMN \w+ TYPE", u):
                    out.append(_hit("PG-REWRITE", "type change rewrites the table under an exclusive lock", file, ln))
            if file.path.startswith("infra/"):
                if re.search(r"deletion_protection\s*=\s*false|skip_final_snapshot\s*=\s*true", ln):
                    out.append(_hit("TF-DESTROY", "removes protection from a stateful resource", file, ln))
                if re.search(r"""actions\s*=\s*\[\s*"\*"\s*\]""", ln):
                    out.append(_hit("IAM-WILDCARD", "grants every action", file, ln))
            if file.path.startswith("deploy/"):
                if "privileged: true" in ln:
                    out.append(_hit("K8S-PRIVILEGED", "privileged container", file, ln))
                if re.search(r"image:\s*\S+:latest\b", ln):
                    out.append(_hit("K8S-TAG", "floating image tag cannot be rolled back to", file, ln))
        if file.path.startswith("infra/"):
            port = None
            egress = False
            for ln in lines:
                egress = egress or ln.strip().startswith("egress")
                if m := re.search(r"from_port\s*=\s*(\d+)", ln):
                    port = int(m.group(1))
                if "0.0.0.0/0" in ln and not egress and port not in (80, 443):
                    out.append(_hit("TF-OPEN", f"port {port} open to the internet", file, ln))
        if is_test(file.path):
            skip = next((ln for ln in lines if re.search(r"\b(it|test|describe)\.skip\(|@pytest\.mark\.skip|\bxit\(", ln)), None)
            before = sum(bool(re.search(r"\b(expect|assert)\b", ln)) for ln in file.removed)
            after = sum(bool(re.search(r"\b(expect|assert)\b", ln)) for ln in file.added)
            if skip:
                out.append(_hit("TEST-SKIPPED", "turns a test off to get green", file, skip))
            elif after < before:
                out.append(_hit("TEST-WEAKENED", "removes assertions", file, next(ln for ln in file.removed if re.search(r"expect|assert", ln))))
    return out


def review_reasons(p: PR) -> list[str]:
    paths = [x.path for x in p.files]
    reasons = []
    if any(x.startswith("api/auth/") for x in paths):
        reasons.append("changes who can see or edit data")
    if any(x.startswith("db/migrations/") for x in paths):
        reasons.append("changes the Postgres schema")
    if any(x.startswith(("infra/", "deploy/")) for x in paths):
        reasons.append("changes production infrastructure")
    source = [x for x in paths if x.startswith(("api/", "web/", "mobile/")) and not is_test(x)]
    if source and not any(is_test(x) for x in paths):
        reasons.append("product code changed with no test")
    return reasons


def decide(p: PR) -> dict[str, Any]:
    blocks = blockers(p)
    reasons = review_reasons(p)
    lane = "BLOCK" if blocks else "HUMAN_REVIEW" if reasons else "AUTO_MERGE"
    return {"lane": lane, "blockers": blocks, "review_reasons": reasons}


# Notional list prices per review, to show the routing; the demo itself pays nothing.
TIERS = {"none": 0.0, "small": 0.004, "large": 0.06}


def route_model(p: PR, decision: dict[str, Any], spent: float = 0.0, cap: float = 5.0) -> dict[str, Any]:
    if all(x.path.startswith("docs/") for x in p.files):
        tier, why = "none", "documentation only"
    elif decision["lane"] == "AUTO_MERGE":
        tier, why = "small", "low risk change"
    else:
        tier, why = "large", "risky change"
    if spent + TIERS[tier] > cap:
        tier = "small" if spent + TIERS["small"] <= cap else "none"
        why = "daily spend cap reached: downgraded"
    return {"tier": tier, "why": why, "notional_usd": TIERS[tier]}
