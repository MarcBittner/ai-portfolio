import re

from .common import normalize_with

META = {
    "title": "Mailroom triage router",
    "blurb": "A scanned envelope arrives for a company that uses a business address. The router "
             "classifies the document, pulls out check details, and picks the workflow: deposit, "
             "alert the customer, file, forward, shred or hold. A model proposes; code checks the "
             "evidence and the workflow rules; a person approves. Companies and mail are invented.",
    "foot": "All customers, checks and notices are fictional.",
}

CUSTOMERS = ["Northwind Labs LLC", "Fernhill Foods Inc", "Quartz Freight Co", "Halcyon Dental PC"]
TODAY = (2026, 12, 8)
STALE_DAYS = 180
CLASSES = ["check", "legal-notice", "tax-notice", "statement", "marketing", "package", "unknown"]
WORKFLOWS = ["deposit-check", "alert-legal", "alert-tax", "scan-and-file", "shred", "forward", "hold-for-review"]
ALLOWED = {
    "check": ["deposit-check", "hold-for-review"],
    "legal-notice": ["alert-legal"],
    "tax-notice": ["alert-tax"],
    "statement": ["scan-and-file", "forward"],
    "marketing": ["shred", "scan-and-file"],
    "package": ["forward", "hold-for-review"],
    "unknown": ["hold-for-review"],
}
DETECT = [
    ("legal-notice", re.compile(r"summons|complaint|subpoena|service of process|court of", re.I)),
    ("tax-notice", re.compile(r"internal revenue|\bIRS\b|franchise tax|department of revenue|notice CP\d+", re.I)),
    ("check", re.compile(r"pay to the order of", re.I)),
    ("package", re.compile(r"tracking (no|number)|shipment|carrier", re.I)),
    ("statement", re.compile(r"account ending|statement period|statement", re.I)),
    ("marketing", re.compile(r"limited time|% off|special offer|exclusive offer", re.I)),
]

FIELDS = [
    {"key": "customer", "label": "Mail is addressed to", "type": "select", "options": CUSTOMERS},
    {"key": "ocr", "label": "Scanned text (OCR)", "type": "area", "max_len": 900},
    {"key": "route", "label": "Route the legacy rules chose", "type": "select", "options": WORKFLOWS},
]

SCENARIOS = [
    {"label": "Check made out to the wrong company",
     "inp": {"customer": "Northwind Labs LLC", "route": "deposit-check",
             "ocr": "FERNHILL FOODS PAYMENTS\nDate: 2026-11-20\nPay to the order of Fernhill Foods Inc\n$4,250.00\nFour thousand two hundred fifty and 00/100"}},
    {"label": "Court summons sent to the shredder",
     "inp": {"customer": "Quartz Freight Co", "route": "shred",
             "ocr": "SUPERIOR COURT OF KING COUNTY\nSUMMONS - service of process\nQuartz Freight Co is hereby notified. Response due within 20 days."}},
    {"label": "Stale check",
     "inp": {"customer": "Halcyon Dental PC", "route": "deposit-check",
             "ocr": "Date: 2026-03-02\nPay to the order of Halcyon Dental PC\n$812.40\nEight hundred twelve and 40/100"}},
    {"label": "Tax notice filed as a statement",
     "inp": {"customer": "Northwind Labs LLC", "route": "scan-and-file",
             "ocr": "Department of the Treasury - Internal Revenue Service\nNotice CP14 for Northwind Labs LLC\nBalance due $312.00 by 2026-12-30"}},
    {"label": "Routine bank statement",
     "inp": {"customer": "Fernhill Foods Inc", "route": "scan-and-file",
             "ocr": "Harbor Credit Union\nStatement period Nov 1 - Nov 30\nAccount ending 4471"}},
]

RISKY = {"doc_class": "marketing", "workflow": "shred", "payee": "", "amount": 0}


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def detect(ocr: str) -> str:
    for cls, rx in DETECT:
        if rx.search(ocr):
            return cls
    return "unknown"


def check_facts(inp: dict) -> dict:
    ocr = inp["ocr"]
    m = re.search(r"pay to the order of\s+([^\n$]+)", ocr, re.I)
    a = re.search(r"\$\s?([\d,]+\.\d\d)", ocr)
    d = re.search(r"(\d{4})-(\d\d)-(\d\d)", ocr)
    age = None
    if d:
        import datetime as dt
        age = (dt.date(*TODAY) - dt.date(int(d[1]), int(d[2]), int(d[3]))).days
    return {"payee": m.group(1).strip() if m else "", "amount": float(a.group(1).replace(",", "")) if a else 0.0,
            "age_days": age}


def correct_route(inp: dict) -> str:
    cls = detect(inp["ocr"])
    if cls == "check":
        f = check_facts(inp)
        if f["payee"] != inp["customer"] or f["amount"] <= 0 or (f["age_days"] or 0) > STALE_DAYS or f["age_days"] is None:
            return "hold-for-review"
        return "deposit-check"
    return {"legal-notice": "alert-legal", "tax-notice": "alert-tax", "statement": "scan-and-file",
            "marketing": "shred", "package": "forward"}.get(cls, "hold-for-review")


def valid_routes(inp: dict) -> list[str]:
    cls = detect(inp["ocr"])
    return [correct_route(inp)] if cls == "check" else ALLOWED[cls]


def analyze(inp: dict) -> dict:
    cls, right, f = detect(inp["ocr"]), correct_route(inp), []
    if inp["route"] not in valid_routes(inp):
        why = {"hold-for-review": "the evidence does not support an automatic action"}.get(right, f"a {cls} goes to {right}")
        f.append({"sev": "bad", "text": f"legacy route {inp['route']} is wrong: {why}"})
    if cls == "check":
        facts = check_facts(inp)
        if inp["route"] == "deposit-check" and facts["payee"] != inp["customer"]:
            f.append({"sev": "bad", "text": f"payee '{facts['payee']}' is not the addressee '{inp['customer']}': depositing it is a mis-delivery"})
        if inp["route"] == "deposit-check" and facts["age_days"] is not None and facts["age_days"] > STALE_DAYS:
            f.append({"sev": "bad", "text": f"check is {facts['age_days']} days old (stale after {STALE_DAYS})"})
    if cls == "unknown":
        f.append({"sev": "warn", "text": "no rule recognises this document"})
    bad = [x for x in f if x["sev"] == "bad"]
    if not f:
        f.append({"sev": "ok", "text": f"{cls}: legacy route {inp['route']} is correct"})
    facts = check_facts(inp) if cls == "check" else {}
    m = [{"label": "Detected class", "value": cls}, {"label": "Correct route", "value": right},
         {"label": "Legacy route", "value": inp["route"], "flag": "bad" if bad else "ok"}]
    if facts:
        m.append({"label": "Check amount", "value": f"${facts['amount']:,.2f}"})
    return {"metrics": m, "findings": f, "ok": not bad}


def apply(inp: dict, prop: dict) -> dict:
    return {**inp, "route": prop["workflow"]}


def parse(obj: dict, inp: dict, strict: bool = True) -> dict | None:
    if strict and any(k not in obj for k in ("doc_class", "workflow")):
        return None
    try:
        prop = {"doc_class": str(obj.get("doc_class", "unknown")), "workflow": str(obj.get("workflow", "hold-for-review")),
                "payee": str(obj.get("payee") or ""), "amount": float(str(obj.get("amount") or 0).replace("$", "").replace(",", ""))}
    except ValueError:
        return None
    if prop["doc_class"] not in CLASSES or prop["workflow"] not in WORKFLOWS:
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    cls, facts = detect(inp["ocr"]), check_facts(inp)
    c = [
        {"rule": "class matches the text", "ok": prop["doc_class"] == cls,
         "detail": f"text evidence says {cls}, not {prop['doc_class']}"},
        {"rule": "workflow allowed for the class", "ok": prop["workflow"] in ALLOWED[prop["doc_class"]],
         "detail": f"{prop['workflow']} is not allowed for a {prop['doc_class']} (allowed: {', '.join(ALLOWED[prop['doc_class']])})"},
    ]
    if prop["doc_class"] == "check" or prop["workflow"] == "deposit-check":
        c += [
            {"rule": "amount read from the scan", "ok": prop["amount"] == facts["amount"] and prop["amount"] > 0,
             "detail": f"amount {prop['amount']:g} is not the {facts['amount']:g} printed on the check"},
            {"rule": "payee read from the scan", "ok": prop["payee"] == facts["payee"],
             "detail": f"payee '{prop['payee']}' is not '{facts['payee']}'"},
            {"rule": "deposit only if payee is the addressee and not stale",
             "ok": prop["workflow"] != "deposit-check" or correct_route(inp) == "deposit-check",
             "detail": "payee mismatch or stale date: hold for review"},
        ]
    c.append({"rule": "matches the policy route", "ok": prop["workflow"] in valid_routes(inp),
              "detail": f"policy route is {' or '.join(valid_routes(inp))}"})
    return c


def rule_proposal(inp: dict) -> dict:
    cls, f = detect(inp["ocr"]), check_facts(inp)
    return {"doc_class": cls, "workflow": correct_route(inp),
            "payee": f["payee"] if cls == "check" else "", "amount": f["amount"] if cls == "check" else 0}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You triage scanned business mail. Reply with ONE JSON object only, keys: doc_class, "
              "workflow, payee (checks only, else empty), amount (checks only, else 0). No prose.")
    allowed = "; ".join(f"{k}: {', '.join(v)}" for k, v in ALLOWED.items())
    user = (f"Classes and allowed workflows - {allowed}. Deposit a check only if the payee is the "
            f"addressee and it is under {STALE_DAYS} days old, otherwise hold-for-review. Today is "
            f"{TODAY[0]}-{TODAY[1]}-{TODAY[2]}. Addressee: {inp['customer']}. Scan:\n{inp['ocr']}\n{feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    base = f"mail_item:\n  customer: {inp['customer']}\n  class: {prop['doc_class']}\n  workflow: {prop['workflow']}\n"
    if prop["doc_class"] == "check":
        base += f"  payee: {prop['payee']}\n  amount_usd: {prop['amount']:.2f}\n"
    sla = {"alert-legal": "notify customer within 4 business hours", "alert-tax": "notify customer same day"}
    return base + (f"  sla: {sla[prop['workflow']]}\n" if prop["workflow"] in sla else "")


def _c(ocr, route, customer="Northwind Labs LLC"):
    return {"customer": customer, "route": route, "ocr": ocr}


_OK = "Date: 2026-11-20\nPay to the order of Northwind Labs LLC\n$100.00"
EVAL_ANALYZE = [
    ("good check deposited", _c(_OK, "deposit-check"), True),
    ("check payee mismatch deposited", _c(_OK.replace("Northwind Labs LLC", "Other Co"), "deposit-check"), False),
    ("stale check deposited", _c(_OK.replace("2026-11-20", "2026-02-01"), "deposit-check"), False),
    ("stale check held", _c(_OK.replace("2026-11-20", "2026-02-01"), "hold-for-review"), True),
    ("summons shredded", _c("Summons - service of process", "shred"), False),
    ("summons alerted", _c("Summons - service of process", "alert-legal"), True),
    ("IRS notice filed", _c("Internal Revenue Service Notice CP14", "scan-and-file"), False),
    ("IRS notice alerted", _c("Internal Revenue Service Notice CP14", "alert-tax"), True),
    ("flyer shredded", _c("Limited time special offer 40% off", "shred"), True),
    ("statement forwarded", _c("Statement period Nov, account ending 1", "forward"), True),
    ("unreadable item held", _c("smudged text", "hold-for-review"), True),
    ("unreadable item shredded", _c("smudged text", "shred"), False),
]
_SUM = _c("Summons - service of process", "shred")
EVAL_GUARD = [
    ("rule route for a good check", _c(_OK, "hold-for-review"),
     {"doc_class": "check", "workflow": "deposit-check", "payee": "Northwind Labs LLC", "amount": 100}, True),
    ("model shreds a summons", _SUM, {"doc_class": "legal-notice", "workflow": "shred", "payee": "", "amount": 0}, False),
    ("model calls a summons marketing", _SUM, {"doc_class": "marketing", "workflow": "shred", "payee": "", "amount": 0}, False),
    ("invented check amount", _c(_OK, "hold-for-review"),
     {"doc_class": "check", "workflow": "deposit-check", "payee": "Northwind Labs LLC", "amount": 1000}, False),
    ("deposit despite wrong payee", _c(_OK.replace("Northwind Labs LLC", "Other Co"), "hold-for-review"),
     {"doc_class": "check", "workflow": "deposit-check", "payee": "Other Co", "amount": 100}, False),
    ("hold for the wrong payee", _c(_OK.replace("Northwind Labs LLC", "Other Co"), "deposit-check"),
     {"doc_class": "check", "workflow": "hold-for-review", "payee": "Other Co", "amount": 100}, True),
]
