"""Synthetic pharmacies, patients and rejected claims. Every name and ID is invented."""
from __future__ import annotations

ALL_DRUGS = [
    "Atorvastatin 20 mg", "Lisinopril 10 mg", "Metformin 500 mg", "Sumatriptan 50 mg", "Semaglutide pen",
    "Dulaglutide pen", "Warfarin 5 mg", "Ibuprofen 800 mg", "Amoxicillin 500 mg", "Rosuvastatin 10 mg",
    "Esomeprazole 40 mg", "Omeprazole 20 mg", "Levothyroxine 50 mcg", "Sertraline 50 mg",
]

PHARMACIES = [("elm-street", "Elm Street Pharmacy"), ("harbor", "Harbor Drug")]


def _c(ref, patient, drug, plan, code, **facts):
    return {"ref": ref, "patient": patient, "drug": drug, "plan": plan, "reject_code": code, "facts": facts}


CLAIMS = {
    "elm-street": [
        _c("RF-3001", "Walt Jensen", "Lisinopril 10 mg", "Northfield Part D", "ADH",
           fills=[["2025-11-03", 30], ["2025-12-08", 30], ["2026-01-19", 30]]),
        _c("RF-3002", "Ana Sol", "Metformin 500 mg", "Meridian Commercial", "ADH",
           fills=[["2025-12-01", 30], ["2026-01-02", 30]], note="Said the copay went up and she cannot afford it."),
        _c("RF-3003", "Otis Greer", "Atorvastatin 20 mg", "Cascade Health", "ADH",
           fills=[["2025-11-20", 30], ["2025-12-22", 30], ["2026-01-21", 30]], note="Call only, no texts."),
        _c("RX-1041", "Dana Ruiz", "Atorvastatin 20 mg", "Northfield Part D", "79",
           last_fill="2026-02-14", last_days_supply=30,
           note="Leaving on a three week trip Thursday, asked to pick up early."),
        _c("RX-1042", "Lee Okafor", "Lisinopril 10 mg", "Meridian Commercial", "07",
           submitted_member_id="MER4471902", card_member_id="MER4471920"),
        _c("RX-1043", "Sam Whitfield", "Esomeprazole 40 mg", "Northfield Part D", "70",
           alternatives=[{"drug": "Omeprazole 20 mg", "covered": True, "tier": 1}], cash_price=86),
        _c("RX-1044", "Priya Nand", "Ibuprofen 800 mg", "Meridian Commercial", "88",
           interaction="ibuprofen with warfarin raises bleeding risk"),
        _c("RX-1045", "Marta Iverson", "Sumatriptan 50 mg", "Cascade Health", "76",
           qty=18, plan_max_qty=9, per_day=0.3),
        _c("RX-1046", "Theo Brandt", "Semaglutide pen", "Cascade Health", "75"),
        _c("RX-1047", "June Park", "Amoxicillin 500 mg", "Meridian Commercial", "88",
           interaction="penicillin class flagged on the profile",
           note="Mom says she got hives the last time she had this."),
        _c("RX-1048", "Cal Moreno", "Metformin 500 mg", "Northfield Part D", "79",
           last_fill="2026-02-20", last_days_supply=30),
    ],
    "harbor": [
        _c("RX-2201", "Ira Feld", "Dulaglutide pen", "Cascade Health", "75",
           pa_number="PA-88213", pa_expires="2026-08-31"),
        _c("RX-2202", "Noor Haddad", "Sertraline 50 mg", "Meridian Commercial", "65",
           coverage_note="Coverage ended 2026-01-31"),
        _c("RX-2203", "Ruth Calder", "Levothyroxine 50 mcg", "Northfield Part D", "79",
           last_fill="2026-02-18", last_days_supply=30,
           note="Doctor said she now takes two a day."),
    ],
}
