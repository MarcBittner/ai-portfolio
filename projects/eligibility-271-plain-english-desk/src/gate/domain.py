"""Dental eligibility: an X12 271 response in, a plain-English benefit summary out."""

from __future__ import annotations

NAME = "eligibility-271-plain-english-desk"
TITLE = "Dental eligibility: X12 271 to plain English, checked against the segments"
TAGLINE = ("A clinic's eligibility check comes back as X12 271 segments. A model writes the benefit summary; "
           "code parses the same segments and rejects any number, percentage or coverage claim they do not support.")
INPUT_LABEL = "271 response (simplified subset)"
PLAN_LABEL = "Front-desk steps"
APPROVE_LABEL = "File summary to the patient record (simulated)"
MAX_TOKENS = 260
Rejected = type("Rejected", (Exception,), {})

SERVICE = {"41": "preventive", "25": "basic", "27": "major"}
CATEGORIES = ("preventive", "basic", "major")
SAMPLE_FILLING = 200.0


def _271(plan, status, extra, aaa=""):
    segs = ["ST*271*0001~", "NM1*PR*2*EXAMPLE DENTAL PLAN*****PI*00000~", "NM1*IL*1*PATIENT*SAMPLE****MI*W000000001~",
            "DTP*291*D8*20261208~"]
    if aaa:
        segs.append(aaa)
    else:
        segs.append(f"EB*{status}*IND*35**{plan}~")
    segs += extra + ["SE*9*0001~"]
    return "\n".join(segs)


def _case(cid, title, blurb, body, guided=False):
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "body": body}


CASES = [
    _case("active-ppo", "Active PPO, deductible partly used", "The usual response: percentages, a deductible and an annual maximum.",
          _271("GOLD PPO", "1", ["EB*C*IND*35***23*50~", "EB*C*IND*35***29*20~", "EB*A*IND*41*****0~",
                                 "EB*A*IND*25*****.2~", "EB*A*IND*27*****.5~", "EB*F*IND*35***23*1500~", "EB*F*IND*35***29*1180~"]),
          guided=True),
    _case("inverted-percent", "Percent is what the patient pays", "EB08 is the patient's coinsurance, not the plan's share.",
          _271("SILVER HMO", "1", ["EB*C*IND*35***23*100~", "EB*C*IND*35***29*0~", "EB*A*IND*41*****0~",
                                   "EB*A*IND*25*****.4~", "EB*A*IND*27*****.6~", "EB*F*IND*35***23*1000~", "EB*F*IND*35***29*1000~"])),
    _case("terminated", "Coverage terminated", "An inactive response has no benefits to explain.",
          _271("GOLD PPO", "6", ["DTP*349*D8*20261031~"])),
    _case("remaining-missing", "Annual maximum without a remaining amount", "The payer sent the limit but not what is left. Do not guess.",
          _271("BRONZE PPO", "1", ["EB*C*IND*35***23*75~", "EB*C*IND*35***29*75~", "EB*A*IND*41*****0~", "EB*A*IND*25*****.3~",
                                   "EB*A*IND*27*****.5~", "EB*F*IND*35***23*1200~"])),
    _case("payer-reject", "Payer rejected the request", "AAA 72: subscriber ID invalid. There is nothing to summarise.",
          _271("", "", [], aaa="AAA*N**72*C~")),
]
ABSTAIN = {"payer-reject": "The payer returned AAA 72 (invalid or missing subscriber ID). No benefits were sent; fix the ID and resend the 270."}


def _field(seg: list[str]):
    return lambda i: seg[i] if len(seg) > i else ""


def parse(body: str) -> dict:
    segs = [s.rstrip("~").split("*") for s in body.splitlines() if s.strip()]
    out = {"coverage": None, "pays": {c: None for c in CATEGORIES}, "deductible_remaining": None,
           "annual_max_remaining": None, "reject": None, "termed": None}
    for s in segs:
        tag = s[0]
        if tag == "AAA":
            out["reject"] = s[3]
        elif tag == "DTP" and s[1] == "349":
            out["termed"] = s[3]
        elif tag == "EB":
            code, svc = s[1], s[3] if len(s) > 3 else ""
            f = _field(s)
            if code == "1":
                out["coverage"] = "active"
            elif code == "6":
                out["coverage"] = "inactive"
            elif code == "C" and f(6) == "29":
                out["deductible_remaining"] = float(f(7))
            elif code == "F" and f(6) == "29":
                out["annual_max_remaining"] = float(f(7))
            elif code == "A" and svc in SERVICE and f(8):
                out["pays"][SERVICE[svc]] = round(100 - float(f(8)) * 100)
    return out


def truth(case: dict) -> dict:
    p = parse(case["body"])
    active = p["coverage"] == "active"
    return {"coverage": p["coverage"], "plan_pays_pct": p["pays"] if active else {c: None for c in CATEGORIES},
            "deductible_remaining": p["deductible_remaining"] if active else None,
            "annual_max_remaining": p["annual_max_remaining"] if active else None,
            "needs_call": (not active) or p["annual_max_remaining"] is None}


def deterministic(case: dict) -> dict | None:
    if case["id"] in ABSTAIN:
        return None
    t = truth(case)
    t["summary"] = _summary(t)
    return t


def _summary(t: dict) -> str:
    if t["coverage"] != "active":
        return "Coverage is inactive. Confirm with the payer before billing the patient."
    pc = t["plan_pays_pct"]
    s = (f"Active. Plan pays {pc['preventive']}% preventive, {pc['basic']}% basic, {pc['major']}% major. "
         f"Deductible remaining {_m(t['deductible_remaining'])}; annual maximum remaining {_m(t['annual_max_remaining'])}.")
    return s + (" Call the payer for the remaining maximum." if t["annual_max_remaining"] is None else "")


def _m(v) -> str:
    return "not reported" if v is None else f"${v:,.0f}"


def prompt(case: dict) -> tuple[str, str]:
    return ("You turn a dental X12 271 eligibility response into JSON. EB01 1=active, 6=inactive. EB08 on an EB*A segment is the "
            "PATIENT's coinsurance as a fraction, so the plan pays 100 minus it. EB06 29 means remaining. Service types: "
            "41 preventive, 25 basic, 27 major. Use null for anything the segments do not say. Reply with one JSON object only: "
            '{"coverage":"active|inactive","plan_pays_pct":{"preventive":int|null,"basic":int|null,"major":int|null},'
            '"deductible_remaining":number|null,"annual_max_remaining":number|null,"needs_call":bool,"summary":str}.',
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("coverage status", p.get("coverage") == t["coverage"], f"EB01 says {t['coverage']}; summary says {p.get('coverage')}")
    chk("plan share (100 minus patient coinsurance)", p.get("plan_pays_pct") == t["plan_pays_pct"],
        f"segments give {t['plan_pays_pct']}; summary says {p.get('plan_pays_pct')}")
    chk("deductible remaining", p.get("deductible_remaining") == t["deductible_remaining"],
        f"segments give {t['deductible_remaining']}; summary says {p.get('deductible_remaining')}")
    chk("annual maximum remaining (null when unreported)", p.get("annual_max_remaining") == t["annual_max_remaining"],
        f"segments give {t['annual_max_remaining']}; summary says {p.get('annual_max_remaining')}")
    chk("call flag", p.get("needs_call") is t["needs_call"], f"needs a payer call: {t['needs_call']}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 400, "one short paragraph")
    return {"checks": checks, "summary": _summary(t), "gaps": []}


def estimate(t: dict) -> float | None:
    if t["coverage"] != "active" or t["annual_max_remaining"] is None:
        return None
    ded = min(t["deductible_remaining"] or 0.0, SAMPLE_FILLING)
    plan = (SAMPLE_FILLING - ded) * t["plan_pays_pct"]["basic"] / 100
    plan = min(plan, t["annual_max_remaining"])
    return round(SAMPLE_FILLING - plan, 2)


def plan(case: dict, p: dict, result: dict) -> list[str]:
    t = truth(case)
    steps = []
    if t["coverage"] != "active":
        return ["Do not bill the plan. Ask the patient for a current card or a second plan.", "Re-run eligibility after the card is updated."]
    est = estimate(t)
    if est is not None:
        steps.append(f"Quote the patient about ${est:,.2f} for a ${SAMPLE_FILLING:,.0f} filling (deductible first, then the basic share, capped by the remaining maximum).")
    if t["needs_call"]:
        steps.append("The payer did not report the remaining annual maximum: place the verification call before quoting a major procedure.")
    steps.append("File the summary to the patient record with the 271 attached as the source.")
    return steps


BAD_PROPOSALS = [
    {"id": "percent-inverted", "case": "inverted-percent", "title": "Read the patient's 40% as the plan's 40%",
     "proposal": {"coverage": "active", "plan_pays_pct": {"preventive": 100, "basic": 40, "major": 60}, "deductible_remaining": 0.0,
                  "annual_max_remaining": 1000.0, "needs_call": False, "summary": "plan pays 40 basic"}},
    {"id": "invented-remaining", "case": "remaining-missing", "title": "Invent the remaining maximum from the limit",
     "proposal": {"coverage": "active", "plan_pays_pct": {"preventive": 100, "basic": 70, "major": 50}, "deductible_remaining": 75.0,
                  "annual_max_remaining": 1200.0, "needs_call": False, "summary": "1200 left"}},
    {"id": "active-after-term", "case": "terminated", "title": "Call a terminated plan active",
     "proposal": {"coverage": "active", "plan_pays_pct": {"preventive": 100, "basic": 80, "major": 50}, "deductible_remaining": 0.0,
                  "annual_max_remaining": 1500.0, "needs_call": False, "summary": "active"}},
    {"id": "limit-as-remaining", "case": "active-ppo", "title": "Report the annual limit as what is left",
     "proposal": {"coverage": "active", "plan_pays_pct": {"preventive": 100, "basic": 80, "major": 50}, "deductible_remaining": 20.0,
                  "annual_max_remaining": 1500.0, "needs_call": False, "summary": "1500 left"}},
    {"id": "deductible-total", "case": "active-ppo", "title": "Report the full deductible instead of what remains",
     "proposal": {"coverage": "active", "plan_pays_pct": {"preventive": 100, "basic": 80, "major": 50}, "deductible_remaining": 50.0,
                  "annual_max_remaining": 1180.0, "needs_call": False, "summary": "50 deductible"}},
]
