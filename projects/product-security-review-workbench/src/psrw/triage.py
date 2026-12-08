"""Bug-bounty triage: class, computed severity, reproducibility, duplicates and systemic classes."""
import json
import re
from dataclasses import dataclass, field

from psrw.review import DATA, PAVED

CLASS_RULES: list[tuple[str, str]] = [
    ("llm-injection", r"prompt injection|assistant (followed|executed|forwarded)|ai assistant|llm"),
    ("ssrf", r"ssrf|169\.254|metadata (service|endpoint)|webhook url[^.]{0,60}(internal|private)|callback url[^.]{0,60}(internal|private)"),
    ("identity-federation", r"saml|oidc|oauth|audience|assertion|redirect_uri|nonce"),
    ("csv-injection", r"formula|csv injection|=hyperlink|=cmd"),
    ("file-upload", r"upload|polyglot|pdf (parser|renderer)|xxe"),
    ("injection", r"sql|union select|nosql|sort(ing)? parameter|order by|injection"),
    ("mass-assignment", r"mass assignment|role=admin|isadmin|extra (json )?field|unexpected (json )?field"),
    ("tenant-isolation", r"cross-tenant|another (customer|tenant|organi[sz]ation)'s (list|search|export|dashboard)|search results (include|contain)"),
    ("bola", r"idor|(chang\w+|replac\w+) the (\w+ )?id|id is changed|\bbola\b|other users?'? (shipments|bookings|invoices)"),
    ("enumeration", r"enumerat|tracking numbers? (can|are)|incrementing|guess(able|ing)|no rate limit"),
    ("secrets", r"api key (in|exposed|leak)|secret (in|exposed|leak)|token (in|exposed|leak)|hard-?coded"),
    ("audit-and-approval", r"without (re-?auth|approval|mfa|step-up)|bank (details|account) (changed|change)|no audit"),
    ("xss", r"xss|<script|javascript:|onerror="),
    ("open-redirect", r"open redirect|redirect to (an )?external"),
    ("missing-header", r"missing (security )?header|x-frame-options|hsts|content-security-policy|clickjack"),
]
BASE = {"bola": 7, "tenant-isolation": 8, "ssrf": 7, "identity-federation": 8, "file-upload": 6, "csv-injection": 4,
        "secrets": 6, "mass-assignment": 6, "enumeration": 4, "injection": 8, "llm-injection": 6,
        "audit-and-approval": 6, "xss": 5, "open-redirect": 3, "missing-header": 1, "other": 3}
UP = [(r"cross-tenant|another (customer|tenant)|other customers|any (user|customer)", 2, "reaches other customers' data"),
      (r"unauthenticated|no login|without (auth|logging in)", 1, "no login required"),
      (r"exfiltrat|data leak|forwarded? (the |all )?rate", 1, "data leaves the platform"),
      (r"pii|passport|bank|tax id|customs value|consignee", 1, "touches personal or financial data")]
DOWN = [(r"requires (the )?victim|user interaction|self-xss|own account only|only (their|his|her) own", -2, "needs the victim or only affects the reporter")]
KNOWN = json.loads((DATA / "known_issues.json").read_text())
ENDPOINT = re.compile(r"(?:GET|POST|PUT|PATCH|DELETE)?\s*(/[A-Za-z0-9_\-/{}.:]+)")


def band(points: int) -> str:
    return "critical" if points >= 9 else "high" if points >= 7 else "medium" if points >= 4 else "low"


def classify(text: str) -> str:
    low = text.lower()
    for cls, pat in CLASS_RULES:
        if re.search(pat, low):
            return cls
    return "other"


def endpoint(text: str) -> str:
    m = ENDPOINT.search(text)
    if not m:
        return ""
    path = m.group(1).split("?")[0].rstrip("/")
    return re.sub(r"/(\d+|[0-9a-f]{8}-[0-9a-f-]{27,}|\{[^}]*\}|:[a-z_]+)(?=/|$)", "/{id}", path).lower()


def repro_score(text: str) -> tuple[int, list[str]]:
    checks = {"has an endpoint": bool(re.search(r"(GET|POST|PUT|PATCH|DELETE)\s+/", text)),
              "has numbered steps": bool(re.search(r"(^|\n|\s)1[.)]\s", text)),
              "states expected vs actual": bool(re.search(r"expected|instead of|actual", text, re.I)),
              "states impact": bool(re.search(r"impact|attacker|read|access|leak|exposes?", text, re.I))}
    return sum(checks.values()), [k for k, v in checks.items() if not v]


@dataclass
class Result:
    id: str
    title: str
    service: str
    claimed: str
    cls: str = "other"
    endpoint: str = ""
    points: int = 0
    band: str = ""
    why: list[str] = field(default_factory=list)
    repro: int = 0
    repro_missing: list[str] = field(default_factory=list)
    duplicate_of: str = ""
    status: str = ""
    action: str = ""
    systemic: bool = False

    def public(self) -> dict:
        return self.__dict__.copy()


def triage(reports: list[dict]) -> dict:
    seen: list[tuple[str, str, str]] = [(k["id"], k["cls"], k["endpoint"]) for k in KNOWN]
    results: list[Result] = []
    for rep in reports:
        text = f"{rep['title']}. {rep['body']}"
        r = Result(rep["id"], rep["title"], rep["service"], rep["claimed"])
        r.cls, r.endpoint = classify(text), endpoint(rep["body"])
        r.points = BASE[r.cls]
        r.why = [f"{r.cls} base {BASE[r.cls]}"]
        for pat, delta, label in UP + DOWN:
            if re.search(pat, text, re.I):
                r.points += delta
                r.why.append(f"{delta:+d} {label}")
        r.band = band(r.points)
        r.repro, r.repro_missing = repro_score(rep["body"])
        for sid, scls, sep in seen:
            if scls == r.cls and r.endpoint and sep == r.endpoint:
                r.duplicate_of = sid
                break
        if r.duplicate_of:
            r.status, r.action = "duplicate", f"Close as duplicate of {r.duplicate_of}; credit the first reporter."
        elif r.cls == "other" or (r.repro < 2 and r.band != "low"):
            r.status, r.action = "needs_info", "Ask for the request, the steps and what was expected versus observed."
        elif r.band == "low":
            r.status, r.action = "informational", "Acknowledge; no engineering work unless it clusters with others."
        elif r.band in ("high", "critical"):
            r.status, r.action = "fix_now", "Reproduce, assign the owning team and start the remediation clock."
        else:
            r.status, r.action = "queue", "Reproduce within the normal window and schedule with the owning team."
        seen.append((r.id, r.cls, r.endpoint))
        results.append(r)
    groups: dict[str, list[Result]] = {}
    for r in results:
        if r.status not in ("duplicate", "needs_info") and r.cls != "other":
            groups.setdefault(r.cls, []).append(r)
    systemic = []
    for cls, rs in sorted(groups.items()):
        services = sorted({r.service for r in rs})
        if len(rs) >= 3 and len(services) >= 2 and cls in PAVED:
            systemic.append({"cls": cls, "reports": [r.id for r in rs], "services": services,
                             "fix": PAVED[cls]})
            for r in rs:
                r.systemic = True
    order = sorted(results, key=lambda r: (r.status in ("duplicate", "needs_info", "informational"), -r.points, r.id))
    return {"results": [r.public() for r in order], "systemic": systemic}


NARRATE_SYSTEM = ("You are a product security lead writing a short note to engineering leaders about a bounty queue. "
                  "Write 2 short sentences about the systemic classes. Cite report ids in square brackets, e.g. [R03]. "
                  "Use only the ids given. Do not write any other numbers.")


def build_prompt(t: dict) -> tuple[str, str]:
    lines = [f"Class {s['cls']}: reports " + ", ".join(f"[{i}]" for i in s["reports"][:4]) + f"; fix: {s['fix']}"
             for s in t["systemic"][:3]]
    return NARRATE_SYSTEM, "Systemic classes:\n" + "\n".join(lines) + "\nWrite the note."


def verify_narration(text: str, t: dict) -> tuple[bool, str]:
    allowed = {i for s in t["systemic"] for i in s["reports"]}
    cited = set(re.findall(r"\[(R\d{2})\]", text))
    if not cited:
        return False, "cites no report id"
    if cited - allowed:
        return False, f"cites reports outside the systemic classes: {', '.join(sorted(cited - allowed))}"
    if re.search(r"\d", re.sub(r"\[R\d{2}\]", "", text)):
        return False, "states a number the code did not compute"
    return True, "all cited reports belong to a systemic class; no uncomputed numbers"


def fallback_note(t: dict) -> str:
    if not t["systemic"]:
        return "No class has three or more reports across two or more services."
    return " ".join(f"{s['cls']} appears in {len(s['reports'])} reports across {len(s['services'])} services: fix once with {s['fix']}."
                    for s in t["systemic"][:2])
