import ast
import re

IDENTIFIERS = [
    ("NHS number", re.compile(r"\b\d{3}[ -]\d{3}[ -]\d{4}\b")),
    ("date of birth", re.compile(r"(?i)\b(?:dob|date of birth|born)\b[:\s]*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}")),
    ("patient name", re.compile(r"\b(?:[Pp]atient|Mr|Mrs|Ms)\.?\s+[A-Z][a-z]+\s+[A-Z][a-z]+\b")),
]
SECRET = re.compile(r"sk-[A-Za-z0-9_-]{8,}")
WRITES_SAFETY_RECORD = {"file_case", "submit_report", "update_safety_db", "send_to_regulator"}
HUMAN_GATE = re.compile(r"(?i)approv|reviewer|confirm|sign_?off")


def identifiers(text):
    return sorted({label for label, rx in IDENTIFIERS if rx.search(text or "")})


def redact(text):
    for label, rx in IDENTIFIERS:
        text = rx.sub(f"[{label} removed]", text)
    return text


FINDINGS = {
    "no_step_limit": (
        "The agent loop has no step limit",
        "An agent that keeps calling tools can run all night against a literature or safety database.",
        ("for step in range(MAX_STEPS):\n    reply = call_model(messages)\n    if not reply.tool_calls:\n"
        "        break\nelse:\n    raise RuntimeError('step limit reached, hand to a person')"),
    ),
    "no_human_gate": (
        "A safety record is written with no human approval",
        "Under pharmacovigilance rules a qualified person answers for each case. The agent drafts, a person files.",
        ("draft = build_case(extracted)\nif not reviewer_approved(draft):\n    queue_for_review(draft)\nelse:\n"
        "    file_case(draft)"),
    ),
    "secret_in_code": (
        "An API key is written into the code",
        "Anyone who can read the notebook can spend on the account and see its logs.",
        "import os\nclient = OpenAI(api_key=os.environ['OPENAI_API_KEY'])",
    ),
    "high_temperature": (
        "Extraction runs at a high temperature",
        "The same adverse event narrative should give the same coded fields every time.",
        "client.chat.completions.create(model=MODEL, messages=messages, temperature=0)",
    ),
    "unguarded_parse": (
        "Model output is parsed with no error handling",
        "A reply that is not valid JSON stops the run, and the case can be lost without anyone noticing.",
        "try:\n    fields = json.loads(text)\nexcept json.JSONDecodeError:\n    queue_for_review(text)",
    ),
    "patient_data": (
        "Patient identifiers are in the post or code",
        "A course forum is not a validated system. Health data there may be a reportable breach.",
        "narrative = redact(narrative)  # before it reaches a prompt, a log or a forum",
    ),
    "syntax": ("The code does not parse", "Python stops before the agent runs at all.", ""),
}


def finding(code, line=None):
    title, why, fix = FINDINGS[code]
    return {"code": code, "title": title, "why": why, "fix": fix, "line": line}


def _name(node):
    return node.attr if isinstance(node, ast.Attribute) else getattr(node, "id", "")


def check_code(code):
    if not (code or "").strip():
        return []
    out = []
    match = SECRET.search(code)
    if match:
        out.append(finding("secret_in_code", code[: match.start()].count("\n") + 1))
    if identifiers(code):
        out.append(finding("patient_data"))
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError) as exc:
        return out + [finding("syntax", getattr(exc, "lineno", None))]
    guarded = {id(n) for t in ast.walk(tree) if isinstance(t, ast.Try) for s in t.body for n in ast.walk(s)}
    gated = any(HUMAN_GATE.search(_name(n)) for n in ast.walk(tree) if isinstance(n, (ast.Name, ast.Attribute)))
    for node in ast.walk(tree):
        if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value:
            counted = any(
                isinstance(n, ast.AugAssign) and isinstance(n.value, ast.Constant) and n.value.value == 1
                for n in ast.walk(node)
            )
            if not counted:
                out.append(finding("no_step_limit", node.lineno))
        if not isinstance(node, ast.Call):
            continue
        name = _name(node.func)
        if name in WRITES_SAFETY_RECORD and not gated:
            out.append(finding("no_human_gate", node.lineno))
        if name == "loads" and id(node) not in guarded:
            out.append(finding("unguarded_parse", node.lineno))
        for kw in node.keywords:
            value = kw.value.value if isinstance(kw.value, ast.Constant) else None
            if kw.arg == "temperature" and isinstance(value, (int, float)) and value > 0.3:
                out.append(finding("high_temperature", node.lineno))
    return sorted(out, key=lambda f: f["line"] or 0)
