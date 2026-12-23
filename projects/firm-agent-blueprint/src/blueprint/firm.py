"""An invented plaintiff firm: one year of closed matters as a step-by-step activity log."""
import random
from functools import lru_cache

ATTORNEYS = 3
INTAKE, CASE_MANAGER, PARALEGAL, ASSOCIATE, PARTNER = (
    "Intake specialist", "Case manager", "Paralegal", "Associate attorney", "Partner")

# step: key, name, role in the written manual, who really does it (role, weight), hands-on hours,
# calendar days, share of matters sent back round, extra days each time
MVA = [
    ("intake", "Intake and screening", INTAKE, [(INTAKE, 8), (PARALEGAL, 2)], 2.0, 4, .10, 3),
    ("open", "Retainer and file opening", PARALEGAL, [(PARALEGAL, 6), (INTAKE, 4)], 1.0, 5, .08, 4),
    ("treatment", "Treatment check-ins", CASE_MANAGER, [(CASE_MANAGER, 1)], 5.0, 150, .00, 0),
    ("records", "Medical records requests", PARALEGAL, [(CASE_MANAGER, 7), (PARALEGAL, 3)], 4.0, 41, .55, 24),
    ("bills", "Bills and liens ledger", PARALEGAL, [(CASE_MANAGER, 6), (PARALEGAL, 4)], 3.0, 14, .35, 12),
    ("chronology", "Medical chronology", ASSOCIATE, [(PARALEGAL, 8), (ASSOCIATE, 2)], 7.0, 18, .15, 6),
    ("demand", "Demand package", ASSOCIATE, [(PARALEGAL, 6), (ASSOCIATE, 4)], 6.0, 16, .30, 9),
    ("review", "Partner sign-off", PARTNER, [(PARTNER, 1)], 1.0, 11, .25, 7),
    ("negotiate", "Negotiation", ASSOCIATE, [(ASSOCIATE, 7), (PARTNER, 3)], 6.0, 55, .10, 20),
    ("disburse", "Settlement and disbursement", PARALEGAL, [(PARALEGAL, 9), (CASE_MANAGER, 1)], 3.0, 26, .20, 14),
]


def _vary(base, changes):
    return [(s[0], *changes[s[0]]) if s[0] in changes else s for s in base]


PREMISES = _vary(MVA, {
    "treatment": ("Treatment check-ins", CASE_MANAGER, [(CASE_MANAGER, 1)], 4.0, 130, .00, 0),
    "demand": ("Demand package", ASSOCIATE, [(ASSOCIATE, 6), (PARALEGAL, 4)], 8.0, 24, .40, 11),
    "negotiate": ("Negotiation", ASSOCIATE, [(ASSOCIATE, 8), (PARTNER, 2)], 9.0, 85, .15, 25),
})
EMPLOYMENT = _vary(MVA, {
    "treatment": ("Agency charge and notice period", PARALEGAL, [(PARALEGAL, 7), (ASSOCIATE, 3)], 4.0, 120, .05, 10),
    "records": ("Personnel file and message collection", PARALEGAL, [(PARALEGAL, 5), (ASSOCIATE, 5)],
                6.0, 36, .45, 18),
    "bills": ("Wage loss calculation", PARALEGAL, [(ASSOCIATE, 6), (PARALEGAL, 4)], 4.0, 10, .30, 8),
    "chronology": ("Event timeline", ASSOCIATE, [(ASSOCIATE, 7), (PARALEGAL, 3)], 9.0, 21, .20, 7),
    "demand": ("Demand letter", ASSOCIATE, [(ASSOCIATE, 8), (PARTNER, 2)], 8.0, 17, .30, 9),
})

CASE_TYPES = {
    "mva": ("Motor vehicle injury", MVA, 90, 14_000),
    "premises": ("Premises liability", PREMISES, 36, 19_000),
    "employment": ("Employment", EMPLOYMENT, 30, 24_000),
}


@lru_cache
def activity_log() -> list[dict]:
    rng = random.Random(7)
    rows = []
    for case_type, (_, steps, matters, fee) in CASE_TYPES.items():
        for n in range(matters):
            matter_fee = round(fee * rng.uniform(.5, 1.6))
            for key, _name, _written, actual, hours, days, rework, extra in steps:
                loops = (rng.random() < rework) + (rng.random() < rework / 3)
                elapsed = days * rng.uniform(.75, 1.3) + loops * extra
                rows.append({
                    "matter": f"{case_type}-{n:03d}", "case_type": case_type, "step": key,
                    "role": rng.choices([r for r, _ in actual], [w for _, w in actual])[0],
                    "hours": hours * rng.uniform(.7, 1.3) * (1 + .4 * loops),
                    "days": elapsed, "loops": loops, "fee": matter_fee,
                })
    return rows
