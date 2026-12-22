"""Invented physicians. Every name, licence and date is generated."""

import random

TODAY = "2026-12-01"
SPECIALTIES = ["Family Medicine", "Internal Medicine", "Emergency Medicine", "Psychiatry", "Anesthesiology"]
STATES = ["MO", "IL", "KS", "IA", "AR"]
_FIRST = ["Ada", "Bo", "Carmen", "Devi", "Elias", "Farah", "Goran", "Hana", "Ivo", "June", "Kofi", "Lena",
          "Mateo", "Nadia", "Omar", "Priya"]
_LAST = ["Abbott", "Baptiste", "Chen", "Dufresne", "Eklund", "Farouk", "Grady", "Haas", "Ibarra", "Jensen",
         "Kowal", "Lindqvist", "Mbeki", "Novak", "Okafor", "Petrov", "Quill", "Rao", "Sato", "Tamm"]
COLUMNS = ["id", "last_name", "first_name", "degree", "specialty", "stage", "finish_year", "home_state",
           "needs_visa", "opt_out_flag", "do_not_contact_on"]


def physicians():
    rng = random.Random(7)
    rows, licenses = [], []
    for i in range(1, 241):
        stage = rng.choice(["Resident", "Resident", "Fellow", "Practicing", "Practicing"])
        finish = None if stage == "Practicing" else rng.choice([2027, 2027, 2028, 2029])
        home = rng.choice(STATES)
        flag = "Y" if rng.random() < 0.07 else "N"
        dnc = f"2026-{rng.randint(1, 11):02d}-{rng.randint(1, 28):02d}" if rng.random() < 0.09 else None
        rows.append((i, rng.choice(_LAST), rng.choice(_FIRST), rng.choice(["MD", "MD", "DO"]),
                     rng.choice(SPECIALTIES), stage, finish, home, int(rng.random() < 0.15), flag, dnc))
        if stage == "Practicing" or rng.random() < 0.4:
            licenses.append((i, home))
        if stage == "Practicing" and rng.random() < 0.3:
            licenses.append((i, rng.choice([s for s in STATES if s != home])))
    return rows, licenses


SAVED_SEARCHES = [
    {"name": "Family medicine for a Missouri clinic, start by 2027",
     "specialty": "Family Medicine", "state": "MO", "available_by": 2027, "sponsor_visa": 0},
    {"name": "Hospitalists, Illinois, start by 2028, visa sponsored",
     "specialty": "Internal Medicine", "state": "IL", "available_by": 2028, "sponsor_visa": 1},
    {"name": "Emergency medicine, any state",
     "specialty": "Emergency Medicine", "state": None, "available_by": None, "sponsor_visa": 0},
    {"name": "Psychiatry, Kansas",
     "specialty": "Psychiatry", "state": "KS", "available_by": None, "sponsor_visa": 1},
    {"name": "Anyone in Iowa finishing by 2027",
     "specialty": None, "state": "IA", "available_by": 2027, "sponsor_visa": 1},
]
