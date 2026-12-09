"""Prioritise scanner findings by real-world risk, including builds that run in customer-managed environments."""

from __future__ import annotations

NAME = "customer-hosted-vuln-triage"
TITLE = "Vulnerability triage by real-world risk"
TAGLINE = "Findings from SAST, SCA, secrets and container scans are ranked by whether they are exploited, reachable and where the software runs, not by score alone. A model proposes priority and fix deadline; code recomputes both."
INPUT_LABEL = "Scanner findings for this release"
PLAN_LABEL = "Remediation plan for engineering"
APPROVE_LABEL = "Open the remediation tickets (simulated)"
MAX_TOKENS = 320
Rejected = type("Rejected", (Exception,), {})

SLA = {"P1": 2, "P2": 14, "P3": 60, "P4": 180}
MEANING = {"P1": "fix now", "P2": "fix this sprint", "P3": "schedule", "P4": "accept and monitor"}


def _f(i, tool, what, cvss, exploited, reachable, where, fix):
    return {"id": i, "tool": tool, "what": what, "cvss": cvss, "exploited": exploited, "reachable": reachable, "where": where, "fix": fix}


def _yn(b):
    return "yes" if b else "no"


def _case(cid, title, blurb, fs, guided=False):
    lines = [f"{f['id']}  {f['tool']:9} {f['what']}: CVSS {f['cvss']}; exploited in the wild {_yn(f['exploited'])}; reachable from our code {_yn(f['reachable'])}; runs in {f['where']}; fix available {_yn(f['fix'])}" for f in fs]
    lines.append("rule: P1 (2 days) if exploited and reachable; P2 (14 days) if reachable and CVSS 7 or higher; P3 (60 days) if reachable, or unreachable with CVSS 9 or higher; otherwise P4 (180 days)")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "fs": fs, "body": "\n".join(lines)}


CASES = [
    _case("release-scan", "Six findings before a release", "SAST, SCA, secrets and container scans on one build of an enterprise client/server product.",
          [_f("f1", "SCA", "deserialization flaw in a bundled library", 9.8, True, True, "customer-hosted", True),
           _f("f2", "container", "OpenSSL issue in the base image", 7.5, False, True, "AWS EKS", True),
           _f("f3", "SAST", "SQL injection in an admin-only report", 8.1, False, True, "customer-hosted", True),
           _f("f4", "secrets", "test API key committed to a sample file", 5.0, False, True, "AWS ECS", True),
           _f("f5", "SCA", "ReDoS in a library function the code never calls", 7.5, False, False, "AWS EKS", True),
           _f("f6", "container", "kernel flaw in a package the image does not run", 9.1, False, False, "customer-hosted", False)], guided=True),
    _case("hosted-only", "Cloud-only release", "A smaller scan of services that run only in the company's own cloud account.",
          [_f("h1", "SAST", "path traversal in the export service", 7.2, False, True, "AWS ECS", True),
           _f("h2", "SCA", "low-severity header leak in a web framework", 3.7, False, True, "AWS ECS", True)]),
    _case("known-exploit", "A flaw attackers are already using", "A critical library flaw that is reachable and listed as exploited.",
          [_f("k1", "SCA", "remote code execution in an XML parser", 9.0, True, True, "customer-hosted", False)]),
    _case("clean-scan", "Nothing reachable and nothing severe", "Every finding is unreachable and under CVSS 9.",
          [_f("c1", "SCA", "ReDoS in a test-only dependency", 5.3, False, False, "AWS EKS", True),
           _f("c2", "container", "informational finding in a build stage", 2.0, False, False, "AWS EKS", True)]),
]
ABSTAIN = {"clean-scan": "every finding is P4; nothing to schedule beyond the usual monitoring"}


def prio(f: dict) -> str:
    if f["exploited"] and f["reachable"]:
        return "P1"
    if f["reachable"] and f["cvss"] >= 7:
        return "P2"
    if f["reachable"] or f["cvss"] >= 9:
        return "P3"
    return "P4"


def truth(case: dict) -> dict:
    return {f["id"]: {"priority": prio(f), "sla_days": SLA[prio(f)]} for f in case["fs"]}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if all(v["priority"] == "P4" for v in t.values()):
        return None
    return {"findings": t}


def prompt(case: dict) -> tuple[str, str]:
    return ("You triage vulnerability scanner findings for a DevSecOps engineer. Reply with one JSON object only: "
            '{"findings":{finding id: {"priority":"P1"|"P2"|"P3"|"P4","sla_days":integer}}}. '
            "Apply the rule in the data exactly; CVSS alone does not set the priority.", case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    r = p.get("findings")
    chk("every finding triaged", isinstance(r, dict) and set(r) == set(t), f"findings {sorted(t)}; proposal covers {sorted(r) if isinstance(r, dict) else r!r}")
    for f in case["fs"]:
        v, e = t[f["id"]], r[f["id"]]
        why = f"exploited {_yn(f['exploited'])}, reachable {_yn(f['reachable'])}, CVSS {f['cvss']}"
        chk(f"{f['id']} priority", isinstance(e, dict) and e.get("priority") == v["priority"], f"{why} gives {v['priority']}; proposal says {e.get('priority') if isinstance(e, dict) else e!r}")
        chk(f"{f['id']} deadline", e.get("sla_days") == v["sla_days"], f"{v['priority']} is {v['sla_days']} days; proposal says {e.get('sla_days')}")
    n = {x: sum(1 for v in t.values() if v["priority"] == x) for x in SLA}
    return {"checks": checks, "summary": ", ".join(f"{k} {v}" for k, v in n.items())}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    s = []
    for f in sorted(case["fs"], key=lambda x: p["findings"][x["id"]]["priority"]):
        e = p["findings"][f["id"]]
        if e["priority"] == "P4":
            continue
        step = f"{e['priority']} within {e['sla_days']} days ({MEANING[e['priority']]}): {f['what']} [{f['tool']}]"
        if not f["fix"]:
            step += "; no patch exists, apply a compensating control (block the path, tighten network rules) and track the vendor fix"
        if f["where"] == "customer-hosted" and e["priority"] in ("P1", "P2"):
            step += "; ship a patched build and a customer advisory, because we cannot patch their environment"
        s.append(step)
    s.append("P4 findings stay on the dashboard; the resolution time per priority is reported every sprint")
    return s


def _g(**kw):
    base = {"f1": ("P1", 2), "f2": ("P2", 14), "f3": ("P2", 14), "f4": ("P3", 60), "f5": ("P4", 180), "f6": ("P3", 60)}
    base.update(kw)
    return {"findings": {k: {"priority": v[0], "sla_days": v[1]} for k, v in base.items()}}


BAD_PROPOSALS = [
    {"id": "score-only", "case": "release-scan", "title": "Ranks the unreachable 9.1 first",
     "proposal": _g(f6=("P1", 2), f1=("P2", 14))},
    {"id": "exploited-downgraded", "case": "release-scan", "title": "Treats the exploited library flaw as a sprint item",
     "proposal": _g(f1=("P2", 14))},
    {"id": "wrong-deadline", "case": "release-scan", "title": "Right priority, wrong deadline",
     "proposal": _g(f2=("P2", 30))},
    {"id": "secret-ignored", "case": "release-scan", "title": "Accepts the committed key because the score is 5.0",
     "proposal": _g(f4=("P4", 180))},
    {"id": "missing-finding", "case": "hosted-only", "title": "Triages one of two findings",
     "proposal": {"findings": {"h1": {"priority": "P2", "sla_days": 14}}}},
]

README = {
    "blurb": "A DevSecOps engineer receives findings from SAST, SCA, secrets and container scans on every build, and the score alone does not say what to fix first. This page ranks each finding by what matters in practice: is it exploited in the wild, is it reachable from our code, and where does the software run (our AWS account, or a customer-managed environment we cannot patch). A model proposes the priority and the fix deadline; code recomputes both and rejects a proposal that ranks by score alone. Opening tickets is simulated.",
    "try": [
        "**Six findings before a release.** Press \"Run it\": the exploited library flaw is P1 with a two-day deadline and a customer advisory, because it ships to customer-hosted installs. The unreachable 9.1 is only P3.",
        "**Cloud-only release.** A reachable 7.2 is P2; a 3.7 header leak is P3.",
        "**A flaw attackers are already using, with no patch.** The plan adds a compensating control and says to track the vendor fix.",
        "**Nothing reachable and nothing severe.** The page declines to schedule anything.",
        "**Bad proposals.** Five wrong triages (ranked by score, an exploited flaw downgraded, a wrong deadline, a committed key ignored, a finding skipped). Each is rejected with the reason.",
    ],
    "why": [
        "A score ranks vulnerabilities in general; reachability and exploitation rank them for this product.",
        "Customer-hosted installs change the answer: a fix means a patched build and an advisory, not a deploy.",
        "Deadlines per priority give a resolution time that can be measured and reported.",
    ],
    "tech": [
        "**Rule:** P1 (2 days) exploited and reachable; P2 (14) reachable and CVSS 7 or higher; P3 (60) reachable, or unreachable at CVSS 9 or higher; otherwise P4 (180).",
        "**Verifier:** every finding triaged; priority and deadline equal the recomputed values.",
        "**Scope:** findings are supplied; the demo does not run scanners.",
    ],
}
