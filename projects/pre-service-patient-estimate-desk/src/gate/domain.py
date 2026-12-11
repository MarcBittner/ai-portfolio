"""Pre-service patient estimate: an X12 271 eligibility response in, a checked out-of-pocket estimate out."""

from __future__ import annotations

NAME = "pre-service-patient-estimate-desk"
TITLE = "Pre-service patient estimate: eligibility to a checked out-of-pocket quote"
TAGLINE = ("Before a scheduled visit, the provider's eligibility check comes back as X12 271 segments. A model writes the "
           "benefit summary; code parses the same segments, rejects any number they do not support, and computes what "
           "the patient will owe so the estimate can go out before the visit.")
INPUT_LABEL = "271 response (simplified subset)"
PLAN_LABEL = "Pre-service steps"
APPROVE_LABEL = "Send the estimate to the patient (simulated)"
MAX_TOKENS = 260
Rejected = type("Rejected", (Exception,), {})

SERVICE = {"98": "office_visit", "4": "imaging", "5": "lab"}
CATEGORIES = ("office_visit", "imaging", "lab")
SAMPLE_SERVICE = "outpatient MRI"
SAMPLE_CHARGE = 1200.0


def _271(plan, status, extra, aaa=""):
    segs = ["ST*271*0001~", "NM1*PR*2*EXAMPLE HEALTH PLAN*****PI*00000~", "NM1*IL*1*PATIENT*SAMPLE****MI*W000000001~",
            "DTP*291*D8*20261214~"]
    if aaa:
        segs.append(aaa)
    else:
        segs.append(f"EB*{status}*IND*30**{plan}~")
    segs += extra + ["SE*9*0001~"]
    return "\n".join(segs)


def _case(cid, title, blurb, body, guided=False):
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "body": body}


CASES = [
    _case("active-ppo", "Active PPO, deductible partly met", "MRI scheduled Monday: coinsurance, a deductible and an out-of-pocket limit.",
          _271("GOLD PPO", "1", ["EB*C*IND*30***23*1500~", "EB*C*IND*30***29*400~", "EB*A*IND*98*****0~",
                                 "EB*A*IND*4*****.2~", "EB*A*IND*5*****.1~", "EB*G*IND*30***23*4000~", "EB*G*IND*30***29*2350~"]),
          guided=True),
    _case("inverted-percent", "Percent is what the patient pays", "EB08 is the patient's coinsurance, not the plan's share. Out-of-pocket nearly met.",
          _271("SILVER HMO", "1", ["EB*C*IND*30***23*2000~", "EB*C*IND*30***29*0~", "EB*A*IND*98*****0~",
                                   "EB*A*IND*4*****.3~", "EB*A*IND*5*****.2~", "EB*G*IND*30***23*5000~", "EB*G*IND*30***29*250~"])),
    _case("terminated", "Coverage terminated", "An inactive response: no estimate from the plan, call the patient first.",
          _271("GOLD PPO", "6", ["DTP*349*D8*20261031~"])),
    _case("remaining-missing", "Out-of-pocket limit without a remaining amount", "The payer sent the limit but not what is left. Do not guess.",
          _271("BRONZE EPO", "1", ["EB*C*IND*30***23*3000~", "EB*C*IND*30***29*3000~", "EB*A*IND*98*****0~", "EB*A*IND*4*****.4~",
                                   "EB*A*IND*5*****.2~", "EB*G*IND*30***23*7000~"])),
    _case("payer-reject", "Payer rejected the request", "AAA 72: subscriber ID invalid. There is nothing to estimate.",
          _271("", "", [], aaa="AAA*N**72*C~")),
]
ABSTAIN = {"payer-reject": "The payer returned AAA 72 (invalid or missing subscriber ID). No benefits were sent; fix the ID from the patient's card and resend the 270 before the visit."}


def _field(seg: list[str]):
    return lambda i: seg[i] if len(seg) > i else ""


def parse(body: str) -> dict:
    segs = [s.rstrip("~").split("*") for s in body.splitlines() if s.strip()]
    out = {"coverage": None, "pays": {c: None for c in CATEGORIES}, "deductible_remaining": None,
           "oop_remaining": None, "reject": None, "termed": None}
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
            elif code == "G" and f(6) == "29":
                out["oop_remaining"] = float(f(7))
            elif code == "A" and svc in SERVICE and f(8):
                out["pays"][SERVICE[svc]] = round(100 - float(f(8)) * 100)
    return out


def truth(case: dict) -> dict:
    p = parse(case["body"])
    active = p["coverage"] == "active"
    return {"coverage": p["coverage"], "plan_pays_pct": p["pays"] if active else {c: None for c in CATEGORIES},
            "deductible_remaining": p["deductible_remaining"] if active else None,
            "oop_remaining": p["oop_remaining"] if active else None,
            "needs_call": (not active) or p["oop_remaining"] is None}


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
    s = (f"Active. Plan pays {pc['office_visit']}% office visits, {pc['imaging']}% imaging, {pc['lab']}% lab. "
         f"Deductible remaining {_m(t['deductible_remaining'])}; out-of-pocket remaining {_m(t['oop_remaining'])}.")
    return s + (" Call the payer for the remaining out-of-pocket amount." if t["oop_remaining"] is None else "")


def _m(v) -> str:
    return "not reported" if v is None else f"${v:,.0f}"


def prompt(case: dict) -> tuple[str, str]:
    return ("You turn a medical X12 271 eligibility response into JSON. EB01 1=active, 6=inactive. EB08 on an EB*A segment is the "
            "PATIENT's coinsurance as a fraction, so the plan pays 100 minus it. EB06 29 means remaining; EB*C is deductible, EB*G is out-of-pocket. "
            "Service types: 98 office_visit, 4 imaging, 5 lab. Use null for anything the segments do not say. Reply with one JSON object only: "
            '{"coverage":"active|inactive","plan_pays_pct":{"office_visit":int|null,"imaging":int|null,"lab":int|null},'
            '"deductible_remaining":number|null,"oop_remaining":number|null,"needs_call":bool,"summary":str}.',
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
    chk("out-of-pocket remaining (null when unreported)", p.get("oop_remaining") == t["oop_remaining"],
        f"segments give {t['oop_remaining']}; summary says {p.get('oop_remaining')}")
    chk("call flag", p.get("needs_call") is t["needs_call"], f"needs a payer call: {t['needs_call']}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 400, "one short paragraph")
    return {"checks": checks, "summary": _summary(t), "gaps": []}


def estimate(t: dict) -> float | None:
    if t["coverage"] != "active" or t["oop_remaining"] is None:
        return None
    ded = min(t["deductible_remaining"] or 0.0, SAMPLE_CHARGE)
    coins = (SAMPLE_CHARGE - ded) * (100 - t["plan_pays_pct"]["imaging"]) / 100
    return round(min(ded + coins, t["oop_remaining"]), 2)


def plan(case: dict, p: dict, result: dict) -> list[str]:
    t = truth(case)
    if t["coverage"] != "active":
        return ["Do not schedule against this plan. Ask the patient for a current card or a second plan before the visit.",
                "Re-run eligibility after the card is updated, then send the estimate."]
    steps = []
    est = estimate(t)
    if est is not None:
        capped = " (capped by the remaining out-of-pocket)" if est == t["oop_remaining"] else ""
        steps.append(f"Estimate the patient owes about ${est:,.2f} for a ${SAMPLE_CHARGE:,.0f} {SAMPLE_SERVICE}: deductible first, "
                     f"then the patient's coinsurance{capped}.")
        steps.append("Offer to collect it before the visit or set up a payment plan.")
    if t["needs_call"]:
        steps.append("The payer did not report the remaining out-of-pocket amount: place the verification call before sending an estimate.")
    steps.append("Store the estimate on the visit with the 271 attached as the source.")
    return steps


BAD_PROPOSALS = [
    {"id": "percent-inverted", "case": "inverted-percent", "title": "Read the patient's 30% as the plan's 30%",
     "proposal": {"coverage": "active", "plan_pays_pct": {"office_visit": 100, "imaging": 30, "lab": 20}, "deductible_remaining": 0.0,
                  "oop_remaining": 250.0, "needs_call": False, "summary": "plan pays 30 imaging"}},
    {"id": "invented-remaining", "case": "remaining-missing", "title": "Invent the remaining out-of-pocket from the limit",
     "proposal": {"coverage": "active", "plan_pays_pct": {"office_visit": 100, "imaging": 60, "lab": 80}, "deductible_remaining": 3000.0,
                  "oop_remaining": 7000.0, "needs_call": False, "summary": "7000 left"}},
    {"id": "active-after-term", "case": "terminated", "title": "Call a terminated plan active",
     "proposal": {"coverage": "active", "plan_pays_pct": {"office_visit": 100, "imaging": 80, "lab": 90}, "deductible_remaining": 0.0,
                  "oop_remaining": 4000.0, "needs_call": False, "summary": "active"}},
    {"id": "limit-as-remaining", "case": "active-ppo", "title": "Report the out-of-pocket limit as what is left",
     "proposal": {"coverage": "active", "plan_pays_pct": {"office_visit": 100, "imaging": 80, "lab": 90}, "deductible_remaining": 400.0,
                  "oop_remaining": 4000.0, "needs_call": False, "summary": "4000 left"}},
    {"id": "deductible-total", "case": "active-ppo", "title": "Report the full deductible instead of what remains",
     "proposal": {"coverage": "active", "plan_pays_pct": {"office_visit": 100, "imaging": 80, "lab": 90}, "deductible_remaining": 1500.0,
                  "oop_remaining": 2350.0, "needs_call": False, "summary": "1500 deductible"}},
]
