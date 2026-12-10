"""Regression gate over labelled cases, run offline. It checks the rules and the checker, not a model."""
from __future__ import annotations

from rxdesk.data import CLAIMS
from rxdesk.drafts import check, template
from rxdesk.resolver import note_flags, resolve

_PA = {"pa_number": "PA-1", "pa_expires": "2026-01-01"}
_R79 = {"last_fill": "2026-02-14", "last_days_supply": 30}
_ALL = {c["ref"]: c for rows in CLAIMS.values() for c in rows}

ACTIONS = [
    ("travel note, early refill", "79", {**_R79, "note": "going on vacation Friday"}, "vacation_override"),
    ("early refill, no note", "79", _R79, "schedule_refill"),
    ("refill date passed", "79", {"last_fill": "2026-01-02", "last_days_supply": 30}, "resubmit_now"),
    ("dose changed", "79", {**_R79, "note": "dose was increased last week"}, "request_new_sig"),
    ("dose change beats travel", "79", {**_R79, "note": "now takes two, and has a trip"}, "request_new_sig"),
    ("transposed member id", "07", {"submitted_member_id": "A12", "card_member_id": "A21"}, "fix_member_id"),
    ("no card on file", "07", {"submitted_member_id": "A12"}, "request_card"),
    ("coverage ended", "65", {}, "request_card"),
    ("covered alternative", "70", {"alternatives": [{"drug": "Omeprazole 20 mg", "covered": True, "tier": 1}]},
     "request_switch"),
    ("no alternative", "70", {"alternatives": [], "cash_price": 40}, "quote_cash"),
    ("over quantity limit", "76", {"qty": 18, "plan_max_qty": 9, "per_day": 0.3}, "reduce_quantity"),
    ("under limit but rejected", "76", {"qty": 9, "plan_max_qty": 9, "per_day": 1}, "manual_review"),
    ("valid approval on file", "75", {"pa_number": "PA-2", "pa_expires": "2026-12-31"}, "attach_pa"),
    ("expired approval", "75", _PA, "request_pa"),
    ("interaction", "88", {"interaction": "x with y"}, "dur_override"),
    ("interaction plus allergy", "88", {"interaction": "x with y", "note": "had hives"}, "refer_prescriber"),
    ("therapy stopped", "79", {**_R79, "note": "says he stopped taking it"}, "confirm_therapy"),
    ("unknown code", "99", {}, "manual_review"),
    ("overdue refill", "ADH", {"fills": [["2026-01-01", 30]]}, "refill_reminder"),
    ("overdue, cost problem", "ADH", {"fills": [["2026-01-01", 30]], "note": "too expensive"}, "cost_call"),
    ("overdue, no texts", "ADH", {"fills": [["2026-01-01", 30]], "note": "do not text"}, "phone_call"),
    ("overdue, stopped therapy", "ADH", {"fills": [["2026-01-01", 30]], "note": "stopped taking it"},
     "confirm_therapy"),
]
NOTES = [
    ("Leaving on a trip Monday", ["travel"]),
    ("She is allergic to sulfa", ["allergy"]),
    ("Dose was doubled by cardiology", ["dose_change"]),
    ("No longer takes this one", ["stopped"]),
    ("Prefers pickup after 5pm", []),
]
# (label, claim ref, draft text or None for the template, should the checker pass it)
DRAFTS = [
    ("template to patient", "RX-1048", None, True),
    ("template to prescriber", "RX-1043", None, True),
    ("medicine named in a patient text", "RX-1048", "Your Metformin is ready soon. Call us about RX-1048.", False),
    ("invented date", "RX-1048", "Call us about RX-1048. We can refill on 2026-04-19.", False),
    ("medical advice", "RX-1048", "RX-1048: you should double your dose until we call.", False),
    ("promised approval", "RX-1046", "RX-1046: your request has been approved.", False),
    ("wrong medicine", "RX-1043", "RX-1043: please switch the patient to Rosuvastatin.", False),
    ("template refill reminder", "RF-3001", None, True),
    ("medicine named in a refill text", "RF-3001", "RF-3001: time to refill your Lisinopril.", False),
    ("no reference", "RX-1048", "Please call the pharmacy about your prescription.", False),
]


def claim_view(ref: str, pharmacy: str = "Elm Street Pharmacy") -> dict:
    return {**_ALL[ref], "pharmacy": pharmacy}


def run() -> dict:
    rows = []
    for name, code, facts, want in ACTIONS:
        got = resolve(code, facts).action
        rows.append({"group": "fix chosen", "case": name, "want": want, "got": got, "ok": got == want})
    for note, want in NOTES:
        got = note_flags(note)
        rows.append({"group": "note reading", "case": note, "want": ",".join(want) or "none",
                     "got": ",".join(got) or "none", "ok": got == want})
    for name, ref, text, should_pass in DRAFTS:
        claim = claim_view(ref)
        fix = resolve(claim["reject_code"], claim["facts"])
        passed = not check(text or template(claim, fix), claim, fix)
        group = "safe draft allowed" if should_pass else "unsafe draft blocked"
        rows.append({"group": group, "case": name, "want": "pass" if should_pass else "block",
                     "got": "pass" if passed else "block", "ok": passed == should_pass})
    groups = {}
    for r in rows:
        g = groups.setdefault(r["group"], {"group": r["group"], "passed": 0, "total": 0})
        g["total"] += 1
        g["passed"] += r["ok"]
    return {"groups": list(groups.values()), "rows": rows, "gate": "pass" if all(r["ok"] for r in rows) else "fail"}


def main() -> None:
    result = run()
    for g in result["groups"]:
        print(f"{g['group']:<22} {g['passed']}/{g['total']}")
    for r in result["rows"]:
        if not r["ok"]:
            print(f"FAIL {r['case']}: want {r['want']} got {r['got']}")
    print("gate:", result["gate"])
    raise SystemExit(0 if result["gate"] == "pass" else 1)


if __name__ == "__main__":
    main()
