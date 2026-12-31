"""Review, rollout rehearsal and release records. Rules decide; nothing here calls a model."""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import re

from .data import ADVISORIES, CANDIDATES, KEYS, SITES

# A real system keeps this in a key service; here it only shows that an edited record is caught.
DEMO_MAC_KEY = b"demo-record-key"

# id, severity, label, path pattern, changed-line pattern, which lines ("+" added, "-" removed)
RULES = [
    ("sig-check", "block", "Update signature check changed or made optional", r"", r"skip_verify|verify_signature|--no-verify|InsecureSkipVerify", "+-"),
    ("tls-off", "block", "TLS certificate or hostname checking turned off", r"", r"CERT_NONE|check_hostname\s*=\s*False|verify\s*=\s*False|InsecureSkipVerify|rejectUnauthorized:\s*false", "+"),
    ("open-net", "block", "Network rule open to the whole internet", r"", r"0\.0\.0\.0/0|::/0", "+"),
    ("sql-text", "block", "SQL built from request text", r"", r"(?i)f[\"'].*\b(select|insert|update|delete)\b.*\{", "+"),
    ("secret", "block", "Looks like a secret in the code", r"", r"BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}|(?i:(password|secret|token)\s*=\s*[\"'][^\"']{8,})", "+"),
    ("safety", "block", "Safety interlock logic changed: needs the safety owner", r"(?i)safety|interlock|estop", r"\S", "+-"),
    ("route", "look", "New or changed API route: check who may call it", r"", r"@(router|app)\.(get|post|put|delete|patch)\b", "+"),
    ("auth", "look", "Sign-in or permission code changed", r"(?i)auth|permission|session", r"\S", "+-"),
    ("ota", "look", "Update or install path changed", r"(?i)(^|/)(ota|update|install|boot)", r"\S", "+-"),
    ("infra", "look", "Cloud infrastructure changed", r"\.tf$|(^|/)k8s/|Dockerfile$", r"\S", "+-"),
]


def changed_lines(path: str, diff: str):
    """(path, sign, text) for each added or removed line; a `+++ b/x` header switches the path."""
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[4:].strip().removeprefix("b/")
        elif line[:1] in "+-" and not line.startswith("--- "):
            yield path, line[0], line[1:]


def classify(diff: str, path: str = "pasted.diff") -> list[dict]:
    hits: dict[tuple, dict] = {}
    for where, sign, text in changed_lines(path, diff[:200_000]):
        for rule, severity, label, path_re, line_re, signs in RULES:
            if sign in signs and re.search(path_re, where) and re.search(line_re, text[:500]):
                hits.setdefault((where, rule), {"rule": rule, "severity": severity, "label": label,
                                                "path": where, "line": f"{sign} {text.strip()[:160]}"})
    return sorted(hits.values(), key=lambda h: h["severity"] != "block")


def _older(a: str, b: str) -> bool:
    return [int(x) for x in a.split(".")] < [int(x) for x in b.split(".")]


def review(candidate: str) -> dict:
    c = CANDIDATES[candidate]
    findings = []

    def add(ident, severity, area, text, waivable=True, detail=""):
        findings.append({"id": ident, "severity": severity, "area": area, "text": text,
                         "waivable": waivable, "detail": detail})

    for change in c["changes"]:
        for h in classify(change["diff"], change["path"]):
            add(f"{h['rule']}:{h['path']}", h["severity"], "code", h["label"], detail=f"{h['path']}  {h['line']}")
    for name, version, previous in c["packages"]:
        if previous is None:
            add(f"new-dep:{name}", "look", "dependency", f"New third-party package {name} {version}")
        elif previous != version:
            add(f"upgrade:{name}", "info", "dependency", f"{name} moved {previous} to {version}")
        for a in ADVISORIES:
            if a["package"] == name and _older(version, a["fixed"]):
                add(a["id"], "block" if a["severity"] == "high" else "look", "dependency",
                    f"{name} {version}: {a['text']} (fixed in {a['fixed']})")
    key = KEYS[c["key"]]
    if key["state"] != "active":
        add(f"key:{c['key']}", "block", "signing", f"Signed with key {c['key']}, which is {key['state']}",
            waivable=False, detail=f"Held as: {key['held']}. Sign again with an active key.")
    digest = hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()
    findings.sort(key=lambda f: ["block", "look", "info"].index(f["severity"]))
    return {"candidate": candidate, "name": c["name"], "version": c["version"], "previous": c["previous"],
            "digest": "sha256:" + digest, "key": {"id": c["key"], **key}, "changes": c["changes"],
            "findings": findings}


def sbom(candidate: str) -> dict:
    c = CANDIDATES[candidate]
    return {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
            "metadata": {"component": {"type": "application", "name": c["name"], "version": c["version"]}},
            "components": [{"type": "library", "name": n, "version": v, "purl": f"pkg:generic/{n}@{v}"}
                           for n, v, _ in c["packages"]]}


def fleet() -> list[dict]:
    robots = []
    for i in range(24):
        robots.append({"id": f"R-{101 + i}", "site": SITES[i % 4], "ring": 1 if i < 2 else 2 if i < 8 else 3,
                       "online": i not in (13, 22), "unlucky": i in (1, 6, 11, 19)})
    return robots


def rehearse(plan: dict) -> dict:
    """fault: none, power_cut (four robots lose power mid-install) or bad_release (new version fails to run)."""
    ab, check = plan["installer"] == "ab", plan["health_check"]
    halted, out = False, []
    for ring in (1, 2, 3):
        failed = False
        for r in (x for x in fleet() if x["ring"] == ring):
            if halted:
                state, why = "old", "rollout halted before this ring"
            elif not r["online"]:
                state, why = "old", "offline: update waits"
            elif plan["fault"] == "power_cut" and r["unlucky"]:
                failed = True
                state, why = ("old", "power lost: started again from the old slot") if ab else \
                             ("stranded", "power lost with half the files written: needs a visit")
            elif plan["fault"] == "bad_release":
                failed = True
                if ab and check:
                    state, why = "rolled_back", "health check failed: went back to the old slot"
                else:
                    state, why = "stranded", "no working version left to start" if check else "no health check: stays on a broken version"
            else:
                state, why = "new", "installed and healthy"
            out.append({**{k: r[k] for k in ("id", "site", "ring")}, "state": state, "why": why})
        halted = halted or (failed and plan["halt_on_failure"])
    counts = {s: sum(1 for r in out if r["state"] == s) for s in ("new", "old", "rolled_back", "stranded")}
    return {"plan": plan, "counts": counts, "robots": out, "halted": halted}


def open_blockers(findings: list[dict], exceptions: list[dict], today: dt.date) -> tuple[list, list, list]:
    """(blockers nobody may waive, blockers still open, exceptions that count)."""
    by_id = {}
    for e in exceptions:
        if e["owner"].strip() and e["reason"].strip() and e["expires"] >= today:
            by_id[e["finding"]] = {**e, "expires": e["expires"].isoformat()}
    blockers = [f for f in findings if f["severity"] == "block"]
    hard = [f for f in blockers if not f["waivable"]]
    still = [f for f in blockers if f["waivable"] and f["id"] not in by_id]
    used = [by_id[f["id"]] for f in blockers if f["waivable"] and f["id"] in by_id]
    return hard, still, used


def _mac(record: dict) -> str:
    body = json.dumps({k: v for k, v in record.items() if k != "mac"}, sort_keys=True)
    return hmac.new(DEMO_MAC_KEY, body.encode(), hashlib.sha256).hexdigest()


def decide(candidate, decision, reviewer, reason, exceptions, plan, chain, now: dt.datetime) -> dict:
    """Raises ValueError when an approval is not allowed."""
    r = review(candidate)
    hard, still, used = open_blockers(r["findings"], exceptions, now.date())
    run = rehearse(plan)
    if decision == "approve":
        problems = []
        if hard:
            problems.append(f"{len(hard)} blocker(s) cannot be waived: {hard[0]['text']}")
        if still:
            problems.append(f"{len(still)} open blocker(s) without a valid exception")
        if run["counts"]["stranded"]:
            problems.append(f"the rollout rehearsal strands {run['counts']['stranded']} robot(s)")
        if problems:
            raise ValueError("Approval refused: " + "; ".join(problems) + ".")
    check = verify(chain)
    if not check["ok"]:
        raise ValueError(f"The record log fails its check at entry {check['first_bad']}; nothing was added.")
    record = {"seq": len(chain) + 1, "at": now.isoformat(timespec="seconds"), "release": f"{r['name']} {r['version']}",
              "artifact": r["digest"], "signing_key": r["key"]["id"], "decision": decision, "reviewer": reviewer,
              "reason": reason, "findings": [f"{f['severity']}: {f['text']}" for f in r["findings"]],
              "exceptions": used, "rehearsal": {**plan, **run["counts"]},
              "previous": chain[-1]["mac"] if chain else ""}
    record["mac"] = _mac(record)
    return record


def verify(chain: list[dict]) -> dict:
    previous = ""
    for i, record in enumerate(chain, 1):
        if (record.get("seq") != i or record.get("previous") != previous
                or not hmac.compare_digest(str(record.get("mac", "")).encode(), _mac(record).encode())):
            return {"ok": False, "first_bad": i, "entries": len(chain)}
        previous = record["mac"]
    return {"ok": True, "first_bad": None, "entries": len(chain)}
