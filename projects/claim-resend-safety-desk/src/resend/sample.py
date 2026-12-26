"""An invented clinic on a Monday morning: four files sent, three of them without a reply."""

import random
from datetime import date, datetime, timedelta

NOW = datetime(2026, 3, 9, 8, 0)
NPI = "1234567893"
PAYERS = {"NF001": ("Northfield Health", 60), "CP002": ("Cedar Plan", 90), "LM003": ("Lakemont Mutual", 180)}
FIRST = ["ANA", "BEN", "CARLA", "DEV", "ELENA", "FARID", "GRACE", "HUGO", "INES", "JONAS", "KEIKO", "LIAM", "MARA", "NOAH", "OLGA", "PRIYA", "QUINN", "ROSA", "SAMIR", "TESSA"]
LAST = ["ABBOTT", "BRANDT", "CHOI", "DIALLO", "EWING", "FERRO", "GUPTA", "HOLM", "IBARRA", "JANSEN", "KOWAL", "LUND", "MENDEZ", "NAKANO", "OKAFOR", "PETROV", "REYES", "SINGH", "TORRES", "VOSS"]
VISITS = [("99213", "148.00", "J069"), ("99214", "212.00", "I10"), ("99203", "186.00", "E119"), ("20610", "264.00", "M1711"), ("93000", "72.00", "R002"), ("11042", "318.00", "L97412")]

# File, time sent, whether it arrived, and when the clearinghouse can first find it.
SENT = [
    (101, datetime(2026, 3, 6, 15, 0), True, datetime(2026, 3, 6, 15, 5), 12),
    (102, datetime(2026, 3, 6, 17, 5), True, datetime(2026, 3, 6, 18, 0), 14),
    (103, datetime(2026, 3, 6, 17, 20), False, None, 9),
    (104, datetime(2026, 3, 9, 7, 10), True, datetime(2026, 3, 9, 11, 0), 5),
]
UNSENT = 3


def build() -> tuple[list[dict[str, str]], dict[str, dict[str, str]]]:
    """The claims as the billing system holds them, and what other systems of the clinic say about the same visits."""
    rng = random.Random(7)
    claims, evidence = [], {}
    names = rng.sample([f"{last}, {first}" for last in LAST for first in FIRST], 60)
    total = sum(s[4] for s in SENT) + UNSENT
    for i in range(total):
        payer_id = rng.choice(list(PAYERS))
        name, limit = PAYERS[payer_id]
        cpt, charge, dx = rng.choice(VISITS)
        dob = date(1950, 1, 1) + timedelta(days=rng.randrange(18_000))
        ago = rng.randrange(6, min(limit, 90) - 12)
        c = {"id": f"HV{2001 + i}", "patient": names[i], "dob": dob.isoformat(), "relation": "self", "member_name": names[i], "member_dob": dob.isoformat(),
             "member_id": f"{payer_id[:2]}{rng.randrange(10**7, 10**8)}", "payer": name, "payer_id": payer_id, "npi": NPI,
             "service_date": (NOW.date() - timedelta(days=ago)).isoformat(), "cpt": cpt, "dx": dx, "charge": charge}
        claims.append(c)
        evidence[c["id"]] = {k: c[k] for k in ("member_id", "member_dob", "dx", "relation")}

    def near_limit(i: int, left: int) -> None:
        claims[i]["service_date"] = (NOW.date() + timedelta(days=left) - timedelta(days=PAYERS[claims[i]["payer_id"]][1])).isoformat()

    def slip(i: int, key: str, value: str) -> None:
        claims[i][key] = value

    slip(3, "member_id", claims[3]["member_id"][:-2] + claims[3]["member_id"][:-3:-1])
    claims[8] |= {"dx": "M545"}
    evidence[claims[8]["id"]]["dx"] = "M5450"
    slip(17, "member_id", claims[17]["member_id"][:-1])
    slip(22, "member_dob", _swap(claims[22]["member_dob"]))
    slip(22, "dob", claims[22]["member_dob"])
    near_limit(14, 5)
    near_limit(28, 1)
    near_limit(31, 2)
    near_limit(33, 4)
    # A child under a parent's coverage, entered as if the child were the subscriber.
    child = claims[41]
    child |= {"patient": child["member_name"].split(",")[0] + ", MILO", "dob": "2017-08-21"}
    evidence[child["id"]]["relation"] = "dependent"
    return claims, evidence


def _swap(day: str) -> str:
    """Month and day the wrong way round, the usual slip at a front desk."""
    y, m, d = day.split("-")
    return f"{y}-{d}-{m}" if int(d) <= 12 and d != m else f"{y}-{m}-{int(d) % 28 + 1:02d}"


CLAIMS, EVIDENCE = build()
SOURCES = {"member_id": "eligibility reply", "member_dob": "eligibility reply", "dx": "chart", "relation": "registration form"}
CHANGED = 5  # accepted on Friday, and the chart was corrected on Monday
