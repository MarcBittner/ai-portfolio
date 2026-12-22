"""Release rules, computed from the records on every read so a stored flag can never go stale."""
import re
from datetime import date

KINDS = ["Discharge summary", "Progress note", "Lab result", "Imaging report", "Medication list", "Billing record"]
CATEGORIES = {
    "psychotherapy": "psychotherapy notes",
    "sud": "substance use programme records",
    "hiv": "HIV results",
}
PATIENT = "patient"


def checks(req: dict, today: date) -> list[dict]:
    a = req["auth"] or {}
    who = "request" if req["requester_type"] == PATIENT else "authorization"
    out = [{"name": f"Signed {who} on file", "ok": bool(a.get("signed")),
            "detail": f"Signed {a['signed']}" if a.get("signed") else "No signature"}]
    if req["requester_type"] != PATIENT:
        exp = a.get("expires")
        live = bool(exp) and date.fromisoformat(exp) >= today
        out.append({"name": "Authorization in date", "ok": live,
                    "detail": f"{'Expires' if live else 'Authorization expired'} {exp}" if exp
                    else "No expiration date"})
        out.append({"name": "Recipient matches the requester", "ok": a.get("recipient") == req["requester"],
                    "detail": f"Names {a.get('recipient') or 'nobody'}"})
    return out


def withheld(req: dict, doc: dict) -> str:
    """Why this document stays out of the package, or an empty string."""
    if doc["kind"] not in req["scope_types"]:
        return "Record type not requested"
    if not req["scope_from"] <= doc["service_date"] <= req["scope_to"]:
        return "Outside the requested dates"
    cat = doc["category"]
    if not cat:
        return ""
    named = cat in (req["auth"] or {}).get("names", [])
    # 45 CFR 164.524(a)(1)(i) and 164.508(a)(2): psychotherapy notes are outside the right of access.
    if cat == "psychotherapy":
        ok = named and req["requester_type"] != PATIENT
    else:
        ok = named or req["requester_type"] == PATIENT
    return "" if ok else f"Authorization does not name {CATEGORIES[cat]}" if req["requester_type"] != PATIENT \
        else "Psychotherapy notes are not part of a patient access request"


def blockers(req: dict, today: date, included: int) -> list[str]:
    out = [c["detail"] for c in checks(req, today) if not c["ok"]]
    if not req["chart_id"]:
        out.append("Patient chart not confirmed")
    elif not included:
        out.append("No record falls inside the request")
    return out


def clock(req: dict, today: date) -> dict:
    left = (req["due"] - today).days
    state = "done" if req["status"] == "Released" else "overdue" if left < 0 else "soon" if left <= 7 else "ok"
    return {"days_left": left, "state": state}


def tokens(name: str) -> set[str]:
    return set(re.findall(r"[a-z]+", name.lower()))


def match_score(req: dict, chart: dict) -> tuple[int, list[str]]:
    why = []
    score = 0
    if chart["dob"] == req["dob"]:
        score += 50
        why.append("date of birth matches")
    else:
        why.append("date of birth differs")
    want, got = tokens(req["patient"]), tokens(chart["name"])
    if want == got:
        score += 30
        why.append("name matches")
    elif want & got:
        score += 15
        why.append("name partly matches")
    street = chart["address"].split(",")[0].lower()
    if street in req["letter"].lower():
        score += 20
        why.append("address is in the letter")
    else:
        why.append("address is not in the letter")
    return score, why
