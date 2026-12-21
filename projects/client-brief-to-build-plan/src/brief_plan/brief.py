import re
from dataclasses import asdict, dataclass

VAGUE = {
    "fast": "How fast? Give a target such as 'results in under 2 seconds for 95% of requests'.",
    "quickly": "How quickly? Name the time limit.",
    "easy": "Easy for whom? Name the user and the task they must finish unaided.",
    "user-friendly": "What does user-friendly mean here: fewer clicks, mobile use, accessibility level?",
    "secure": "Secure against what? Name the data, the roles and any compliance rule (e.g. SOC 2, HIPAA).",
    "scalable": "How many users, records and requests today and in a year?",
    "etc": "The list ends with 'etc'. Ask the client to finish it; each missing item is hidden scope.",
    "integrate": "Integrate with which system, over which interface, and who owns the credentials?",
    "real-time": "Real time means seconds or milliseconds? Push or refresh is acceptable?",
    "flexible": "Flexible in which way? Ask for the two changes they expect to make first.",
    "report": "Which fields, which filters, which format (screen, CSV, PDF) and how often?",
    "notify": "Notify by email, SMS or in-app, and what are the opt-out rules?",
}
NFR = ("fast", "quickly", "secure", "scalable", "available", "uptime", "backup", "audit", "compliance", "encrypt", "gdpr", "hipaa")
VERBS = ("see", "create", "add", "edit", "update", "delete", "remove", "view", "list", "search", "approve", "assign", "upload",
         "export", "import", "track", "send", "pay", "book", "cancel", "login", "log in", "manage", "schedule", "report", "notify")
STOP = {"the", "a", "an", "to", "of", "and", "or", "for", "their", "our", "all", "each", "any", "we", "they", "should",
        "must", "can", "will", "be", "able", "need", "want", "customers", "customer", "users", "user", "staff", "that",
        "with", "from", "in", "on", "by", "it", "is", "are", "as", "when", "so", "also", "new", "existing", "own"}
METHOD = {"create": "POST", "add": "POST", "upload": "POST", "send": "POST", "book": "POST", "pay": "POST",
          "import": "POST", "notify": "POST", "schedule": "POST", "assign": "POST", "approve": "POST", "cancel": "POST",
          "edit": "PATCH", "update": "PATCH", "delete": "DELETE", "remove": "DELETE"}


@dataclass
class Requirement:
    id: str
    text: str
    kind: str
    actor: str
    action: str
    resource: str


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+|;\s+|,\s+and\s+|•|\s-\s", text)
    return [p.strip(" -*\t") for p in parts if len(p.strip(" -*\t")) > 8]


def _actor(s: str) -> str:
    m = re.search(r"\b(customers?|clients?|admins?|managers?|staff|dispatchers?|technicians?|patients?|drivers?|"
                  r"accountants?|agents?|owners?|members?|employees?|students?|teachers?)\b", s, re.I)
    return m.group(1).lower().rstrip("s") if m else "user"


def _action(s: str) -> str:
    low = s.lower()
    hits = [(m.start(), v) for v in VERBS if (m := re.search(rf"\b{v}(s|es|ed|ing)?\b", low))]
    return min(hits)[1] if hits else ""


BOUND = {"online", "up", "when", "for", "over", "before", "after", "from", "to", "in", "on", "by", "with", "and", "or", "that", "so"}


def _singular(w: str) -> str:
    return w[:-1] if w.endswith("s") and not w.endswith("ss") else w


def _resource(s: str, action: str, prev: str = "item") -> str:
    low = s.lower()
    i = low.find(action)
    words = re.findall(r"[a-z][a-z-]+", low[i + len(action):] if i >= 0 else low)
    if words and words[0].rstrip("s") in ("it", "them", "the"):
        if words[0] in ("it", "them"):
            return prev
    phrase: list[str] = []
    for w in words:
        if w in BOUND and phrase:
            break
        if w in STOP or w in VERBS or w in BOUND:
            continue
        phrase.append(w)
        if len(phrase) == 2:
            break
    if action == "notify":
        return "notification"
    return _singular(phrase[-1]) if phrase else prev


def extract(brief: str) -> list[Requirement]:
    out = []
    for s in _sentences(brief):
        low = s.lower()
        is_nfr = any(w in low for w in NFR) and not any(re.search(rf"\b{v}(s|es|ed|ing)?\b", low) for v in VERBS[:12])
        action = _action(s)
        prev = out[-1].resource if out else "item"
        out.append(Requirement(f"R{len(out) + 1}", s, "non-functional" if is_nfr else "functional" if action else "context", _actor(s),
                               action, _resource(s, action, prev)))
    return out


def questions(reqs: list[Requirement], brief: str) -> list[dict]:
    qs, seen = [], set()
    for r in reqs:
        low = r.text.lower()
        for word, q in VAGUE.items():
            if re.search(rf"\b{re.escape(word)}", low) and word not in seen:
                seen.add(word)
                qs.append({"req": r.id, "trigger": word, "question": q})
    if not re.search(r"\b(login|log in|sign in|account|role|admin|permission)", brief.lower()):
        qs.append({"req": "-", "trigger": "no roles stated", "question": "Who may see and change what? List the roles."})
    if not re.search(r"\b(deadline|by \w+ \d|launch|go-live|week|month|quarter)", brief.lower()):
        qs.append({"req": "-", "trigger": "no date", "question": "Is there a launch date or event the work must hit?"})
    return qs


def api_sketch(reqs: list[Requirement]) -> list[dict]:
    seen, eps = set(), []
    for r in reqs:
        if r.kind != "functional":
            continue
        res = r.resource
        method = METHOD.get(r.action, "GET")
        coll = f"/{res}" if res.endswith("s") else f"/{res}s"
        path = coll if method in ("POST", "GET") else f"{coll}/{{id}}"
        if r.action in ("approve", "cancel", "assign"):
            path = f"{coll}/{{id}}/{r.action}"
        key = (method, path)
        if key in seen:
            continue
        seen.add(key)
        eps.append({"method": method, "path": path, "req": r.id, "actor": r.actor})
    return eps


def acceptance(reqs: list[Requirement]) -> list[dict]:
    tests = []
    for r in reqs:
        if r.kind == "functional":
            tests.append({"req": r.id, "given": f"a signed-in {r.actor}", "when": f"they {r.action} a {r.resource}",
                          "then": f"the {r.resource} change is saved and shown back to them"})
            tests.append({"req": r.id, "given": f"a visitor who is not a {r.actor}", "when": f"they try to {r.action} a {r.resource}",
                          "then": "the request is refused with 403 and nothing changes"})
        elif r.kind == "non-functional":
            tests.append({"req": r.id, "given": "the system under expected load", "when": "the stated limit is measured",
                          "then": "the measured value meets the number the client signs off (see open questions)"})
    return tests


def effort(reqs: list[Requirement], qs: list[dict]) -> dict:
    f = sum(1 for r in reqs if r.kind == "functional")
    n = sum(1 for r in reqs if r.kind == "non-functional")
    base = f * 1.5 + n * 2
    risk = 1 + 0.08 * len(qs)
    return {"functional": f, "non_functional": n, "open_questions": len(qs),
            "dev_days_low": round(base, 1), "dev_days_high": round(base * risk * 1.4, 1),
            "note": "Range widens by 8% per unanswered question; answer them to narrow it."}


def build_plan(brief: str) -> dict:
    reqs = extract(brief)
    qs = questions(reqs, brief)
    return {"requirements": [asdict(r) for r in reqs], "questions": qs, "api": api_sketch(reqs),
            "acceptance": acceptance(reqs), "effort": effort(reqs, qs)}
