"""Rank security findings on a platform that hosts regulated apps, and choose a fix that lasts."""

from __future__ import annotations

NAME = "platform-vuln-lasting-fix-desk"
TITLE = "Security findings, fixed so they do not page twice"
TAGLINE = "For a platform that hosts regulated apps: each scanner, pentest or on-call finding gets a priority, a decision between a one-off patch and a new secure default, and the audit evidence it owes. A model proposes; code recomputes and rejects."
INPUT_LABEL = "Open security findings on the platform"
PLAN_LABEL = "Fix plan and evidence to collect"
APPROVE_LABEL = "Open the fix tickets and evidence tasks (simulated)"
MAX_TOKENS = 320
Rejected = type("Rejected", (Exception,), {})

SLA = {"P1": 2, "P2": 14, "P3": 60, "P4": 180}
WIDE = 20
RECERT_DAYS = 36

# layer -> (where the secure default lives, the check that stops a recurrence)
LAYERS = {
    "docker": ("rebuild the base image every app inherits", "an image scan blocks a release that uses the old digest"),
    "terraform": ("change the shared Terraform module so the safe setting is the default", "a policy check fails any plan that overrides it"),
    "cloudformation": ("change the CloudFormation template new stacks start from", "a drift check flags any stack that differs"),
    "ansible": ("put the setting in the Ansible baseline role", "a nightly check run reports any host that differs"),
    "app": ("move the guard into the shared library the services use", "a test in CI fails a service that bypasses it"),
}
CONTROLS = {"vuln": "vulnerability management", "network": "network protection", "access": "access control", "logging": "audit logging", "config": "configuration management"}


def _f(i, source, what, cvss, exploited, reachable, layer, apps, seen, control, fix=True):
    return {"id": i, "source": source, "what": what, "cvss": cvss, "exploited": exploited, "reachable": reachable,
            "layer": layer, "apps": apps, "seen": seen, "control": control, "fix_available": fix}


def _yn(b):
    return "yes" if b else "no"


def _line(f):
    return (f"{f['id']}  {f['source']:8} {f['what']}: CVSS {f['cvss']}; exploited {_yn(f['exploited'])}; reachable {_yn(f['reachable'])}; "
            f"customer apps affected {f['apps']}; times seen before {f['seen']}; patch available {_yn(f['fix_available'])}")


RULE = ("priority rule: P1 (2 days) if exploited and reachable; P2 (14 days) if reachable and CVSS 7 or higher; P3 (60 days) if reachable, or CVSS 9 or higher; otherwise P4 (180 days)\n"
        f"fix rule: \"default\" if seen before at least once, or {WIDE} or more customer apps are affected; otherwise \"patch\"")


def _case(cid, title, blurb, fs, guided=False):
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "fs": fs, "body": "\n".join([_line(f) for f in fs] + [RULE])}


CASES = [
    _case("weekly-review", "This week's findings", "Image scan, cloud config scan, dependency scan, pentest and one on-call page.",
          [_f("f1", "image", "TLS library flaw in the default app base image", 9.8, True, True, "docker", 140, 0, "vuln"),
           _f("f2", "on-call", "customer database security group open to the internet", 8.2, False, True, "terraform", 1, 2, "network"),
           _f("f3", "deps", "auth bypass in a Ruby gem used by the deploy API", 7.5, False, True, "app", 1, 0, "access"),
           _f("f4", "pentest", "error page of an internal tool leaks a stack trace", 5.3, False, True, "app", 1, 0, "config"),
           _f("f5", "image", "critical flaw in a build-only tool that never ships", 9.1, False, False, "docker", 3, 0, "vuln")], guided=True),
    _case("paged-again", "Paged for the same thing again", "A log bucket became readable from outside for the third time.",
          [_f("p1", "on-call", "log storage bucket allows public read", 6.5, False, True, "cloudformation", 1, 2, "logging")]),
    _case("no-patch", "Exploited, and no patch yet", "A flaw in the SSH daemon on platform hosts is being exploited and the vendor has not shipped a fix.",
          [_f("n1", "advisory", "remote code execution in the SSH daemon on platform hosts", 9.0, True, True, "ansible", 60, 0, "vuln", False)]),
    _case("quiet-week", "Nothing urgent and nothing repeating", "Both findings are unreachable, low, new and contained.",
          [_f("q1", "deps", "ReDoS in a test-only dependency", 5.3, False, False, "app", 1, 0, "vuln"),
           _f("q2", "image", "informational finding in a build stage", 2.0, False, False, "docker", 2, 0, "vuln")]),
]
ABSTAIN = {"quiet-week": "every finding is P4, none has happened before and none is widespread; keep monitoring"}


def prio(f: dict) -> str:
    if f["exploited"] and f["reachable"]:
        return "P1"
    if f["reachable"] and f["cvss"] >= 7:
        return "P2"
    if f["reachable"] or f["cvss"] >= 9:
        return "P3"
    return "P4"


def fix_kind(f: dict) -> str:
    return "default" if f["seen"] >= 1 or f["apps"] >= WIDE else "patch"


def truth(case: dict) -> dict:
    return {f["id"]: {"priority": prio(f), "fix": fix_kind(f)} for f in case["fs"]}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if all(v == {"priority": "P4", "fix": "patch"} for v in t.values()):
        return None
    return {"findings": t}


def prompt(case: dict) -> tuple[str, str]:
    return ("You triage security findings for a platform security engineer. Reply with one JSON object only: "
            '{"findings":{finding id: {"priority":"P1"|"P2"|"P3"|"P4","fix":"patch"|"default"}}}. '
            "Apply both rules in the data exactly.", case["body"])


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
        e = e if isinstance(e, dict) else {}
        chk(f"{f['id']} priority", e.get("priority") == v["priority"], f"exploited {_yn(f['exploited'])}, reachable {_yn(f['reachable'])}, CVSS {f['cvss']} gives {v['priority']}; proposal says {e.get('priority')}")
        chk(f"{f['id']} lasting fix", e.get("fix") == v["fix"], f"seen before {f['seen']}, apps affected {f['apps']} calls for \"{v['fix']}\"; proposal says \"{e.get('fix')}\"")
    urgent = sum(1 for v in t.values() if v["priority"] in ("P1", "P2"))
    defaults = sum(1 for v in t.values() if v["fix"] == "default")
    return {"checks": checks, "summary": f"{urgent} urgent (P1 or P2); {defaults} fixed as a platform default"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    steps, monitored = [], 0
    for f in sorted(case["fs"], key=lambda x: p["findings"][x["id"]]["priority"]):
        e = p["findings"][f["id"]]
        if e["priority"] == "P4" and e["fix"] == "patch":
            monitored += 1
            continue
        where, guard = LAYERS[f["layer"]]
        step = f"{e['priority']} within {SLA[e['priority']]} days: {f['what']}. "
        if not f["fix_available"]:
            step += "No patch exists, so first restrict network access to the service and watch for the exploit. "
        if e["fix"] == "default":
            step += f"Lasting fix: {where}; {guard}."
        else:
            step += "Patch this instance and close."
        step += f" Evidence ({CONTROLS[f['control']]}): the merged change, a clean re-scan and the date closed."
        if f["exploited"] and f["reachable"]:
            step += " Open an incident, check logs for prior use and tell affected customers what was found."
        steps.append(step)
    if monitored:
        steps.append(f"{monitored} P4 finding(s) stay on the dashboard")
    steps.append(f"Recertification is {RECERT_DAYS} days out (fictional date): each closed ticket files its own evidence, so nobody gathers screenshots in the last week")
    return steps


def _g(**kw):
    base = {"f1": ("P1", "default"), "f2": ("P2", "default"), "f3": ("P2", "patch"), "f4": ("P3", "patch"), "f5": ("P3", "patch")}
    base.update(kw)
    return {"findings": {k: {"priority": v[0], "fix": v[1]} for k, v in base.items()}}


BAD_PROPOSALS = [
    {"id": "close-the-port-again", "case": "weekly-review", "title": "Closes the open port by hand, for the third time",
     "proposal": _g(f2=("P2", "patch"))},
    {"id": "patch-one-image", "case": "weekly-review", "title": "Patches the base image flaw app by app",
     "proposal": _g(f1=("P1", "patch"))},
    {"id": "score-only", "case": "weekly-review", "title": "Ranks by score: the build-only 9.1 goes first",
     "proposal": _g(f5=("P1", "patch"))},
    {"id": "exploited-downgraded", "case": "weekly-review", "title": "Leaves the exploited flaw for next sprint",
     "proposal": _g(f1=("P2", "default"))},
    {"id": "skipped-pentest", "case": "weekly-review", "title": "Drops the pentest finding",
     "proposal": {"findings": {k: v for k, v in _g()["findings"].items() if k != "f4"}}},
]

README = {}
