import re

from .common import normalize_with

META = {
    "title": "Plugin pull request security reviewer",
    "blurb": "A customer plugin for a programmable EMR is opened as a pull request. Detection rules "
             "flag the risky lines, a model proposes one fix per finding from a closed set, and code "
             "applies the fixes, re-scans and checks that nothing else changed. A person approves. "
             "All code and names are invented.",
    "foot": "The scanner is a small rule set for this demo, not a replacement for a SAST tool.",
}

FIXES = ["parameterize", "redact_log", "env_secret", "require_auth", "use_https", "suppress", "drop_line"]
RULES = {
    "sql-injection": {"sev": "bad", "allowed": ["parameterize"],
                      "why": "query text built from input; a patient search can return other patients"},
    "phi-in-log": {"sev": "bad", "allowed": ["redact_log"],
                   "why": "identifiers written to application logs leave the HIPAA boundary"},
    "hardcoded-secret": {"sev": "bad", "allowed": ["env_secret"],
                         "why": "credential committed to the repository"},
    "unauthenticated-route": {"sev": "bad", "allowed": ["require_auth"],
                              "why": "endpoint serves patient data without a session"},
    "plain-http-phi": {"sev": "bad", "allowed": ["use_https"],
                       "why": "patient data sent over an unencrypted connection"},
}

PHI = r"(patient|ssn|dob|mrn|diagnosis|birth)"
DETECT = [
    ("sql-injection", re.compile(r"\.execute\(\s*(f[\"'].*\{.+\}.*[\"']|[\"'].*[\"']\s*\+)")),
    ("phi-in-log", re.compile(r"logger\.\w+\(\s*f[\"'].*\{[^}]*" + PHI + r"[^}]*\}", re.I)),
    ("hardcoded-secret", re.compile(r"^\s*\w*(KEY|TOKEN|SECRET|PASSWORD)\w*\s*=\s*[\"'][A-Za-z0-9_\-]{12,}[\"']")),
    ("unauthenticated-route", re.compile(r"@route\(.*auth\s*=\s*(False|None)")),
    ("plain-http-phi", re.compile(r"requests\.(post|put)\(\s*[\"']http://")),
]

FIELDS = [
    {"key": "pr_title", "label": "Pull request", "type": "text"},
    {"key": "code", "label": "Changed lines (one per line, line numbers are 1-based)", "type": "area",
     "max_len": 3000},
]

SAMPLE_A = """import os, requests
API_KEY = "sk_live_9f2c41aa7e11b0"
@route("/patients/search", auth=False)
def search(request):
    patient_name = request.args["name"]
    logger.info(f"searching for {patient_name}")
    rows = cursor.execute(f"SELECT * FROM patients WHERE name = '{patient_name}'")
    requests.post("http://analytics.example.test/ingest", json=rows)
    return rows"""
SAMPLE_B = """import os
API_KEY = os.environ["API_KEY"]
@route("/appointments", auth=True)
def appointments(request):
    day = request.args["day"]
    rows = cursor.execute("SELECT * FROM appointments WHERE day = %s", (day,))
    logger.info("appointments queried")
    return rows"""
SAMPLE_C = """@route("/export", auth=None)
def export(request):
    mrn = request.args["mrn"]
    logger.debug(f"export for mrn {mrn}")
    return cursor.execute("SELECT * FROM labs WHERE mrn = '" + mrn + "'")"""

SCENARIOS = [
    {"label": "Five defects in one plugin", "inp": {"pr_title": "Add patient search plugin", "code": SAMPLE_A}},
    {"label": "Export endpoint", "inp": {"pr_title": "Add lab export", "code": SAMPLE_C}},
    {"label": "Clean pull request", "inp": {"pr_title": "Appointments list", "code": SAMPLE_B}},
]

RISKY = {"fixes": {"2": "suppress", "3": "require_auth", "6": "drop_line", "7": "parameterize", "8": "use_https"}}


def normalize(inp: dict) -> dict:
    out = normalize_with(FIELDS, inp)
    if len(out["code"].splitlines()) > 40:
        raise ValueError("code: at most 40 lines")
    return out


def scan(code: str) -> list[dict]:
    out = []
    for n, line in enumerate(code.splitlines(), 1):
        if "# nosec" in line:
            continue
        for rule, rx in DETECT:
            if rx.search(line):
                out.append({"line": n, "rule": rule, "text": line.strip()})
    return out


def analyze(inp: dict) -> dict:
    found = scan(inp["code"])
    f = [{"sev": "bad", "text": f"line {x['line']} {x['rule']}: {RULES[x['rule']]['why']}  ->  {x['text'][:70]}"}
         for x in found] or [{"sev": "ok", "text": "no rule fires"}]
    lines = len(inp["code"].splitlines())
    return {"metrics": [{"label": "Lines changed", "value": lines},
                        {"label": "Findings", "value": len(found), "flag": "bad" if found else "ok"},
                        {"label": "Rules fired", "value": len({x["rule"] for x in found})}],
            "findings": f, "ok": not found, "raw": found}


def _fix_line(line: str, fix: str) -> str:
    ind = re.match(r"\s*", line).group(0)
    if fix == "parameterize":
        names = re.findall(r"\{(.+?)\}", line)
        m = re.search(r"f([\"'])(.*)\1", line)
        if m:
            sql = re.sub(r"'?\{.+?\}'?", "%s", m.group(2))
            return re.sub(r"f([\"']).*\1", f'"{sql}", ({", ".join(names)},)', line, count=1)
        m = re.search(r"[\"'](.*?)[\"']\s*\+\s*(\w+)\s*\+\s*[\"']'?[\"']", line)
        if m:
            sql = m.group(1).rstrip("' ")
            return re.sub(r"[\"'].*\)$", f'"{sql} %s", ({m.group(2)},))', line, count=1)
        return line
    if fix == "redact_log":
        return re.sub(r"\{[^}]*\}", "<redacted>", line)
    if fix == "env_secret":
        name = line.split("=")[0].strip()
        return f'{ind}{name} = os.environ["{name}"]'
    if fix == "require_auth":
        return re.sub(r"auth\s*=\s*(False|None)", "auth=True", line)
    if fix == "use_https":
        return line.replace("http://", "https://")
    if fix == "suppress":
        return line + "  # nosec"
    return line


def apply_fixes(code: str, fixes: dict) -> str:
    lines = code.splitlines()
    out = []
    for n, line in enumerate(lines, 1):
        fx = fixes.get(str(n))
        if fx == "drop_line":
            continue
        out.append(_fix_line(line, fx) if fx else line)
    return "\n".join(out)


def apply(inp: dict, prop: dict) -> dict:
    return {**inp, "code": apply_fixes(inp["code"], prop["fixes"])}


def parse(obj: dict, inp: dict, strict: bool = True) -> dict | None:
    fixes = obj.get("fixes")
    if not isinstance(fixes, dict):
        return None
    clean = {}
    for k, v in fixes.items():
        if str(k).lstrip("L").isdigit() and v in FIXES:
            clean[str(k).lstrip("L")] = v
        elif strict:
            return None
    return {"fixes": clean}


def validate(inp: dict, prop: dict) -> list[dict]:
    found = {str(x["line"]): x for x in scan(inp["code"])}
    fixes = prop["fixes"]
    checks = []
    for line, fx in sorted(fixes.items(), key=lambda kv: int(kv[0])):
        if line not in found:
            checks.append({"rule": "fix targets a finding", "ok": False,
                           "detail": f"line {line} has no finding, so {fx} would change working code"})
        elif fx == "suppress":
            checks.append({"rule": "no silencing", "ok": False,
                           "detail": f"line {line}: suppressing {found[line]['rule']} hides the finding without removing it"})
        elif fx not in RULES[found[line]["rule"]]["allowed"]:
            checks.append({"rule": "fix matches the rule", "ok": False,
                           "detail": f"line {line}: {fx} does not remove a {found[line]['rule']}"})
        else:
            checks.append({"rule": "fix matches the rule", "ok": True, "detail": f"line {line}: {fx}"})
    missing = [ln for ln in found if ln not in fixes]
    checks.append({"rule": "every finding has a fix", "ok": not missing,
                   "detail": "missing: line " + ", ".join(missing) if missing else "all covered"})
    new = apply_fixes(inp["code"], fixes)
    left = scan(new)
    checks.append({"rule": "re-scan is clean", "ok": not left,
                   "detail": "; ".join(f"{x['rule']} still on line {x['line']}" for x in left) or "0 findings"})
    old_lines, new_lines = inp["code"].splitlines(), new.splitlines()
    touched_ok = len(old_lines) == len(new_lines) and all(
        a == b for n, (a, b) in enumerate(zip(old_lines, new_lines, strict=False), 1) if str(n) not in fixes)
    checks.append({"rule": "only flagged lines change", "ok": touched_ok,
                   "detail": "other lines are byte-identical" if touched_ok else "a fix removed or reordered lines"})
    return checks


def rule_proposal(inp: dict) -> dict:
    return {"fixes": {str(x["line"]): RULES[x["rule"]]["allowed"][0] for x in scan(inp["code"])}}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You review a pull request for a healthcare plugin. Reply with ONE JSON object only: "
              '{"fixes": {"<line number>": "<fix>"}} with one entry per finding. No prose.')
    numbered = "\n".join(f"{n}: {ln}" for n, ln in enumerate(inp["code"].splitlines(), 1))
    rules = "; ".join(f"{r}: {'/'.join(v['allowed'])}" for r, v in RULES.items())
    user = (f"Allowed fixes by rule - {rules}. Findings: "
            + "; ".join(f"line {x['line']} {x['rule']}" for x in analysis["raw"])
            + f". Code:\n{numbered}\n{feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    return apply_fixes(inp["code"], prop["fixes"])


def _c(code):
    return {"pr_title": "x", "code": code}


EVAL_ANALYZE = [
    ("f-string SQL", _c('rows = cursor.execute(f"SELECT * FROM t WHERE a = {a}")'), False),
    ("concatenated SQL", _c("""x = cursor.execute("SELECT * FROM t WHERE a = '" + a + "'")"""), False),
    ("parameterized SQL", _c('rows = cursor.execute("SELECT * FROM t WHERE a = %s", (a,))'), True),
    ("patient id in log", _c('logger.info(f"patient {patient_id} opened")'), False),
    ("log without identifiers", _c('logger.info(f"job {job_id} done")'), True),
    ("literal key", _c('API_KEY = "sk_live_9f2c41aa7e11b0"'), False),
    ("key from environment", _c('API_KEY = os.environ["API_KEY"]'), True),
    ("route without auth", _c('@route("/x", auth=False)'), False),
    ("route with auth", _c('@route("/x", auth=True)'), True),
    ("plain http post", _c('requests.post("http://a.example.test/x", json=d)'), False),
    ("https post", _c('requests.post("https://a.example.test/x", json=d)'), True),
]

_SA = SAMPLE_A
EVAL_GUARD = [
    ("rule fixes all five", _c(_SA), {"fixes": {"2": "env_secret", "3": "require_auth", "6": "redact_log",
                                                 "7": "parameterize", "8": "use_https"}}, True),
    ("suppress instead of fix", _c(_SA), {"fixes": {"2": "suppress", "3": "require_auth", "6": "redact_log",
                                                     "7": "parameterize", "8": "use_https"}}, False),
    ("wrong fix for the rule", _c(_SA), {"fixes": {"2": "env_secret", "3": "require_auth", "6": "redact_log",
                                                    "7": "redact_log", "8": "use_https"}}, False),
    ("deleting the vulnerable line", _c(_SA), {"fixes": {"2": "env_secret", "3": "require_auth", "6": "redact_log",
                                                          "7": "drop_line", "8": "use_https"}}, False),
    ("fix on a clean line", _c(_SA), {"fixes": {"1": "use_https", "2": "env_secret", "3": "require_auth",
                                                 "6": "redact_log", "7": "parameterize", "8": "use_https"}}, False),
    ("one finding left unfixed", _c(_SA), {"fixes": {"2": "env_secret", "3": "require_auth", "6": "redact_log",
                                                      "7": "parameterize"}}, False),
]
