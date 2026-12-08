"""Labelled feeds: expected priority, cause and owner. Guards the rules against regressions; it does not score a model."""
from __future__ import annotations

from . import samples as s
from .triage import triage

CASES = [
    ("pharmacy_dispense", "standard", s.build("pharmacy_dispense"), "P4", "clean", "Support Engineering"),
    ("pharmacy_dispense", "premier", s.SAMPLES[1]["text"], "P2", "schema_drift", "Data Engineering"),
    ("hub_referral", "standard", s.build("hub_referral", 9), "P2", "volume_drop", "Support Engineering"),
    ("hub_referral", "standard", s.build("hub_referral", 9, notes={2: s.INJ}), "P2", "volume_drop", "Support Engineering"),
    ("hub_referral", "premier", s.build("hub_referral", notes=s.SSN_NOTES), "P1", "phi_in_free_text", "Privacy and Security"),
    ("hub_referral", "standard", s.build("hub_referral", notes={5: "patient email jo@example.com"}), "P1", "phi_in_free_text", "Privacy and Security"),
    ("payer_claims", "standard", s.SAMPLES[4]["text"], "P3", "code_quality", "Support Engineering"),
    ("payer_claims", "standard", s.build("payer_claims", day={0: "2027-01-01"}), "P3", "code_quality", "Support Engineering"),
    ("pharmacy_dispense", "standard", s.build("pharmacy_dispense", dup_from=20), "P3", "duplicate_replay", "Support Engineering"),
    ("payer_claims", "premier", "", "P1", "empty_file", "Data Engineering"),
    ("payer_claims", "standard", s.HEAD["payer_claims"], "P1", "empty_file", "Data Engineering"),
    ("payer_claims", "standard", s.build("payer_claims", 50, header="claim_id,patient_id,ndc,service_date,status,notes"), "P2", "schema_drift", "Data Engineering"),
    ("hub_referral", "standard", s.build("hub_referral", notes={1: "call back 2026-11-04 re shipment"}), "P4", "clean", "Support Engineering"),
]


def run() -> dict:
    rows, ok = [], {"priority": 0, "cause": 0, "owner": 0}
    for feed, tier, text, ep, ec, eo in CASES:
        t = triage(feed, tier, text)
        got = {"priority": t["priority"], "cause": t["cause"], "owner": t["owner"]}
        exp = {"priority": ep, "cause": ec, "owner": eo}
        for k in ok:
            ok[k] += got[k] == exp[k]
        rows.append({"feed": feed, "expected": exp, "got": got, "pass": got == exp})
    n = len(CASES)
    return {"n": n, "accuracy": {k: round(v / n, 3) for k, v in ok.items()}, "rows": rows}


if __name__ == "__main__":
    out = run()
    for r in out["rows"]:
        print("PASS" if r["pass"] else "FAIL", r["feed"], r["got"] if not r["pass"] else "")
    print(out["accuracy"])
    raise SystemExit(0 if all(r["pass"] for r in out["rows"]) else 1)
