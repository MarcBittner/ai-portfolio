"""Merge findings, replay them against both versions of the code, gate the pull request, draft tickets."""

import inspect
import re
from urllib.parse import unquote_plus

from . import data, target

RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}
SEVERITY = {"blocker": "critical", "critical": "high", "major": "medium", "p1": "critical", "p2": "high"}
SLA_DAYS = {"critical": 2, "high": 7, "medium": 30, "low": 90}

FINDINGS = {
    "sqli": {"title": "SQL injection in attendee search", "file": "registration/search.py", "code": ("search_vulnerable", "search_fixed"),
             "why": "The search text is pasted into the SQL string, so it can rewrite the query.",
             "fix": "Pass the event and search text as query parameters.", "log": r"/search\?q=.*('|\bor\b|--|union)"},
    "idor": {"title": "Any registrant record readable by id", "file": "registration/record.py", "code": ("record_vulnerable", "record_fixed"),
             "why": "The record is looked up by id alone. The signed-in organiser's event is never checked.",
             "fix": "Add the organiser's event to the lookup.", "log": r"/api/attendees/2\d\d "},
    "traversal": {"title": "Badge template path leaves its folder", "file": "registration/templates.py", "code": ("template_vulnerable", "template_fixed"),
                  "why": "A name such as ../app/settings.env is joined onto the folder and followed.",
                  "fix": "Normalise the path and refuse anything outside the badge folder.", "log": r"/template\?name=.*\.\."},
    "xss": {"title": "Script injection in badge preview", "file": "registration/badge.py", "code": ("badge_vulnerable", "badge_fixed"),
            "why": "The attendee's display name is written into HTML as is.",
            "fix": "Escape the name before putting it in HTML.", "log": r"/preview\?name=.*<"},
    "md5": {"title": "MD5 used for a page cache key", "file": "registration/cache.py", "code": ("cache_key",),
            "why": "The hash only names a cache entry. It protects no password, token or signature.",
            "fix": "No code change needed. Record the reason and mark it accepted in the scanner.", "log": None},
    "dep": {"title": "Vulnerable version of example-pdf-render", "file": "requirements.txt", "code": (),
            "why": "The advisory applies only when render_from_url() is called.",
            "fix": "Upgrade to 2.1.4 in the next dependency update.", "log": None},
}


def _sources():
    rows = [("SonarQube", r["key"], SEVERITY[r["severity"].lower()], f"{r['rule']}: {r['message']}") for r in data.SONARQUBE]
    rows += [("Tenable", r["key"], r["risk"].lower(), f"{r['plugin']}: {r['name']} at {r['url']}") for r in data.TENABLE]
    rows += [("Bug bounty", r["key"], SEVERITY[r["priority"].lower()], f"{r['id']}: {r['title']}") for r in data.BUG_BOUNTY]
    rows += [("Dependency audit", r["key"], r["severity"].lower(), f"{r['package']} {r['installed']}: {r['advisory']}") for r in data.DEPENDENCIES]
    return rows


def _attempt(key, fixed):
    """Send the attack to one version of the handler. Returns (request, response, attack_succeeded)."""
    db = target.database()
    pick = 1 if fixed else 0
    fn = getattr(target, FINDINGS[key]["code"][pick])
    if key == "sqli":
        q = "' OR 1=1 --"
        rows = fn(db, "summit-24", q)
        leaked = any(email == "cleo@example.com" for _, email in rows)
        return f"organiser of summit-24 searches for {q}", rows, leaked
    if key == "idor":
        row = fn(db, "summit-24", 201)
        return "organiser of summit-24 opens attendee 201 (registered for expo-24)", row or "404 not found", row is not None
    if key == "traversal":
        body = fn("../app/settings.env")
        return "GET badge template ../app/settings.env", body or "404 not found", bool(body) and "DB_PASSWORD" in body
    payload = "<img src=x onerror=alert(1)>"
    body = fn(payload)
    return f"preview a badge for the name {payload}", body, "<img" in body


def replay(key, fixed=False):
    if key == "md5":
        return {"verdict": "false positive", "request": "trace every caller of cache_key()", "response": target.cache_key("summit-24", 1),
                "note": "Only used to name a cached page."}
    if key == "dep":
        called = data.DEPENDENCIES[0]["vulnerable_call"] in data.DEPENDENCY_CALLS
        return {"verdict": "confirmed" if called else "not reachable", "request": "search the service for render_from_url()",
                "response": "calls found: " + ", ".join(data.DEPENDENCY_CALLS), "note": "The vulnerable function is never called."}
    request, response, worked = _attempt(key, fixed)
    if worked:
        verdict, note = "confirmed", "The attack worked against this code."
    elif _normal_use(key, fixed):
        verdict, note = "fixed", "The attack failed and the normal request still works."
    else:
        # A fix that also breaks the feature must not pass.
        verdict, note = "broken fix", "Normal use now fails."
    return {"verdict": verdict, "request": request, "response": response, "note": note}


def _normal_use(key, fixed):
    db = target.database()
    fn = getattr(target, FINDINGS[key]["code"][1 if fixed else 0])
    if key == "sqli":
        return fn(db, "summit-24", "Ana") == [["Ana Ruiz", "ana@example.com"]]
    if key == "idor":
        return (fn(db, "summit-24", 101) or [""])[0] == "Ana Ruiz"
    if key == "traversal":
        return fn("speaker.svg") == "<svg>speaker badge</svg>"
    return "Ben Ito" in fn("Ben Ito")


def log_hits(key):
    pattern = FINDINGS[key]["log"]
    return [line for line in data.ACCESS_LOG if pattern and re.search(pattern, unquote_plus(line), re.I)]


def finding(key, fixed=False):
    meta = FINDINGS[key]
    reports = [r for r in _sources() if r[1] == key]
    severity = min((r[2] for r in reports), key=RANK.__getitem__)
    result = replay(key, fixed)
    if result["verdict"] in ("false positive", "not reachable"):
        severity = "low"
    return {
        "key": key, "title": meta["title"], "file": meta["file"], "severity": severity, "why": meta["why"], "fix": meta["fix"],
        "sources": [{"tool": r[0], "detail": r[3]} for r in reports], "replay": result,
        "code_before": inspect.getsource(getattr(target, meta["code"][0])) if meta["code"] else None,
        "code_after": inspect.getsource(getattr(target, meta["code"][1])) if len(meta["code"]) > 1 else None,
        "log_hits": log_hits(key), "fixable": len(meta["code"]) > 1, "fixed": fixed and len(meta["code"]) > 1,
    }


def board(fixed=()):
    items = sorted((finding(k, k in fixed) for k in FINDINGS), key=lambda f: (f["replay"]["verdict"] != "confirmed", RANK[f["severity"]], f["key"]))
    blocking = [f["key"] for f in items if f["replay"]["verdict"] in ("confirmed", "broken fix") and f["severity"] in ("critical", "high", "medium")]
    return {
        "pull_request": data.PULL_REQUEST, "findings": items, "reports": len(_sources()),
        "gate": {"passed": not blocking, "blocking": blocking},
    }


def ticket(key, fixed=False):
    f = finding(key, fixed)
    lines = [
        f["why"], "", "Reported by: " + ", ".join(s["tool"] for s in f["sources"]),
        f"Replay: {f['replay']['request']}", f"Result: {f['replay']['verdict']}. {f['replay']['note']}",
        "", "Fix: " + f["fix"],
    ]
    if f["log_hits"]:
        lines += ["", "Matching requests in today's access log (check whether this is an incident):", *f["log_hits"]]
    return {
        "project": "APPSEC", "issuetype": "Bug" if f["replay"]["verdict"] == "confirmed" else "Task",
        "summary": f"[{f['severity']}] {f['title']} ({f['file']})", "priority": f["severity"],
        "due_in_days": SLA_DAYS[f["severity"]], "description": "\n".join(lines),
    }
