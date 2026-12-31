"""Pattern checks on one change. Deliberately simple: each finding names the line so a person can judge it."""

import re

NEVER, LEAD = "never", "lead"

RULES = {
    "card-data": ("critical", NEVER, "Card data reaches the server",
                  "Take the card in a hosted form and pass only the token."),
    "secret": ("critical", NEVER, "A credential is written into the code",
               "Load it from the secret store, and rotate the one committed."),
    "auth": ("critical", NEVER, "A gateway-facing endpoint has no sign-in check",
             "Require authentication on the route."),
    "ownership": ("high", NEVER, "A record is read by id without an ownership check",
                  "Compare the record's owner with the caller before using it."),
    "log": ("high", NEVER, "A whole request or card object is logged",
            "Log ids and outcome codes only."),
    "idempotency": ("high", NEVER, "A money call has no idempotency key",
                    "Derive a key from the record and send it with the call."),
    "unknown-outcome": ("high", NEVER, "A timeout is treated as a decline",
                        "Mark it pending and reconcile with the gateway before any retry."),
    "rate-limit": ("high", LEAD, "No rate limit or bot protection on the endpoint",
                   "Add a per-caller limit, or name the edge rule that covers it."),
    "blocking-save": ("medium", LEAD, "A save or login waits on the gateway",
                      "Queue the call and let a background job finish it."),
    "design-note": ("process", LEAD, "Significant work has no design note",
                    "Write one page: what changes, what can fail, how it is undone."),
    "checklist": ("process", LEAD, "The ticket checklist and quality scan are not done",
                  "Complete both on the ticket."),
    "second-reviewer": ("process", NEVER, "A payment change has one reviewer",
                        "A second person approves payment-related changes."),
    "failure-tests": ("process", LEAD, "No test for the failure paths",
                      "Test decline, timeout and duplicate submit."),
    "training": ("process", LEAD, "The author's secure-coding training is out of date",
                 "Finish the annual course."),
    "version-matrix": ("process", LEAD, "Supported platform versions are untested",
                       "Run the change on every supported version."),
    "open-findings": ("high", NEVER, "Critical or high scan findings are still open",
                      "Close them before the change goes to QA."),
}

CARD = re.compile(r"(?i)\b(?:\w+\.)?(card_?number|cvv2?|cvc|security_?code|card_?expiry|pan)\b")
SECRET = re.compile(r"""(?i)\b\w*(api_?key|secret|password|passwd)\w*\s*[:=]\s*[@$]?["'][^"']{6,}["']""")
MONEY = re.compile(r"(?i)\.\s*(charge|refund|capture|sale|process_?payment|void)(async)?\s*\(")
ROUTE = re.compile(r"\[Http(Get|Post|Put|Patch|Delete)\b|@http\.route\(|@(app|router)\.(route|get|post|put|delete)\(")
AUTHED = re.compile(r"""\[Authorize\b|auth\s*=\s*["']user["']|login_required|Depends\(\s*\w*(auth|user)""")
OPEN = re.compile(r"""\[AllowAnonymous|auth\s*=\s*["'](public|none)["']""")
LIMIT = re.compile(r"(?i)rate_?limit|captcha|limiter|throttl")
BY_ID = re.compile(r"(?i)\b(invoice|order|customer|account|transaction|payment)_?id\b")
OWNED = re.compile(r"(?i)merchant_?id|owner|partner_id\s*(==|!=)|belongsto|check_access|authorizeasync|forbid\(")
LOG = re.compile(r"(?i)(\blog\w*\.\w+|\bprint|console\.write\w*)\s*\(.*\b(request|payload|body|card\w*)\b")
CATCH = re.compile(r"(?i)\b(catch|except)\b.*time(d)?_?out")
FAILED = re.compile(r"""(?i)["'](declined|failed|cancell?ed)["']""")
RETRY = MONEY
SAVE = re.compile(r"(?i)\b(def|Task|void|IActionResult)\b.*?\b(write|create|save\w*|log_?in\w*|action_post|OnSave\w*)\s*\(")


def _code_lines(code):
    """Numbered lines with comments blanked, so a commented-out word is not a finding."""
    out = []
    for n, line in enumerate(code.splitlines(), 1):
        out.append((n, re.sub(r"(^\s*#.*$)|((?<![:\"'])//.*$)", "", line)))
    return out


def _first(lines, pattern):
    return next((n for n, text in lines if pattern.search(text)), None)


def _scan(code):
    lines = _code_lines(code)
    text = "\n".join(t for _, t in lines)
    hits = {}

    def hit(rule, n):
        if n and rule not in hits:
            hits[rule] = n

    hit("card-data", _first(lines, CARD))
    hit("secret", _first(lines, SECRET))
    hit("log", _first(lines, LOG))

    route = _first(lines, ROUTE)
    if route:
        if OPEN.search(text) or not AUTHED.search(text):
            hit("auth", route)
        if not LIMIT.search(text):
            hit("rate-limit", route)
        if BY_ID.search(text) and not OWNED.search(text):
            hit("ownership", _first(lines, BY_ID))

    money = _first(lines, MONEY)
    if money and not re.search(r"(?i)idempoten", text):
        hit("idempotency", money)

    for i, (n, t) in enumerate(lines):
        if CATCH.search(t):
            after = "\n".join(x for _, x in lines[i + 1:i + 6])
            if FAILED.search(after) or RETRY.search(after):
                hit("unknown-outcome", n)

    inside = None
    for n, t in lines:
        indent = len(t) - len(t.lstrip())
        if SAVE.search(t):
            inside = indent
        elif inside is not None and t.strip() and indent <= inside and t.strip() not in ("{", "}"):
            inside = None
        elif inside is not None and MONEY.search(t):
            hit("blocking-save", n)
    return hits


def _versions(value):
    return [v.strip() for v in value.split(",") if v.strip()]


def _process(code, facts):
    found = {}
    if facts["significant"] and not facts["design_note"]:
        found["design-note"] = ""
    for rule, key in (("checklist", "checklist"), ("failure-tests", "failure_tests"), ("training", "training")):
        if not facts[key]:
            found[rule] = ""
    payment = MONEY.search(code) or CARD.search(code) or re.search(r"(?i)pay|invoice|gateway", code)
    if payment and not facts["second_reviewer"]:
        found["second-reviewer"] = ""
    missing = [v for v in _versions(facts["supported"]) if v not in _versions(facts["tested"])]
    if missing:
        found["version-matrix"] = "not run on " + ", ".join(missing)
    if facts["open_critical"] or facts["open_high"]:
        found["open-findings"] = f"{facts['open_critical']} critical, {facts['open_high']} high"
    return found


def check(title, code, facts, waivers):
    findings = []
    source = code.splitlines()
    hits = [(r, n, source[n - 1].strip()[:160]) for r, n in _scan(code).items()]
    hits += [(r, None, detail) for r, detail in _process(code, facts).items()]
    for rule, line, detail in hits:
        severity, waiver, problem, fix = RULES[rule]
        reason = waivers.get(rule, "").strip()[:300]
        waived = waiver == LEAD and bool(reason)
        findings.append({
            "rule": rule, "severity": severity, "problem": problem, "fix": fix, "line": line, "detail": detail,
            "decides": "Not waivable: the standard has decided" if waiver == NEVER
            else "Tech lead may waive, with a written reason",
            "waivable": waiver == LEAD, "waived": waived, "reason": reason if waived else "",
            "blocks": not waived,
        })
    order = {"critical": 0, "high": 1, "medium": 2, "process": 3}
    findings.sort(key=lambda f: order[f["severity"]])
    held = sum(f["blocks"] for f in findings)
    verdict = "Ready for QA" if not held else f"Held: {held} item{'s' if held != 1 else ''} to clear before QA"
    return {"ready": not held, "verdict": verdict, "findings": findings,
            "record": _record(title, verdict, findings)}


def _record(title, verdict, findings):
    out = [f"Change: {title}", f"Decision: {verdict}"]
    for f in findings:
        where = f" (line {f['line']})" if f["line"] else ""
        state = f"waived by tech lead: {f['reason']}" if f["waived"] else "open"
        out.append(f"- [{f['severity']}] {f['problem']}{where}: {state}")
    if not findings:
        out.append("- No findings from these checks. Review by people still applies.")
    return "\n".join(out)
