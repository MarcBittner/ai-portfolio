"""Invented clinic data from a fixed seed: a history, and three later deliveries that each go wrong."""
import random
from datetime import datetime, timedelta

LINES = ["primary care", "behavioral health", "cardiology", "dermatology"]
WAIT_HOURS = {"primary care": 14, "behavioral health": 40, "cardiology": 60, "dermatology": 52}
MARKETS = ["north", "central", "south"]
FIRST = ["Ada", "Ben", "Cleo", "Dev", "Ines", "Juno", "Kofi", "Lena", "Mateo", "Nia", "Omar", "Priya"]
LAST = ["Quill", "Marsh", "Vale", "Okoro", "Lind", "Ferro", "Sato", "Bright", "Nune", "Reyes"]
START = datetime(2026, 9, 1)
TODAY = datetime(2026, 12, 1)
PATIENTS = 240


def _stamp(moment: datetime) -> str:
    return moment.replace(second=0, microsecond=0).isoformat()


def _tendency(member: str) -> float:
    return random.Random(f"tendency-{member}").choice([0.2, 0.5, 1, 1, 3])


def _pick(rng: random.Random, members: list[str]) -> str:
    return rng.choices(members, weights=[_tendency(x) for x in members])[0]


class _Maker:
    def __init__(self, seed: int, tag: str):
        self.rng = random.Random(seed)
        self.tag = tag
        self.data = {s: [] for s in ("patients", "requests", "visits", "claims", "wearable", "model_scores")}

    def care(self, at: datetime, member: str, seen_by: datetime):
        rng, data = self.rng, self.data
        line = rng.choices(LINES, weights=[55, 20, 10, 15])[0]
        n = len(data["requests"]) + 1
        request = f"RQ-{self.tag}{n:05d}"
        data["requests"].append(
            {"request_id": request, "member_id": member, "requested_at": _stamp(at), "service_line": line})
        seen = at + timedelta(hours=max(0.5, rng.gauss(WAIT_HOURS[line], WAIT_HOURS[line] / 2)))
        if seen > seen_by:
            return
        visit = f"V-{self.tag}{n:05d}"
        data["visits"].append({"visit_id": visit, "request_id": request, "member_id": member, "service_line": line,
                               "mode": rng.choices(["virtual", "clinic pod", "home"], weights=[60, 30, 10])[0],
                               "started_at": _stamp(seen)})
        data["claims"].append({
            "claim_id": f"C-{self.tag}{n:05d}", "member_id": member, "service_date": seen.date().isoformat(),
            "received_at": _stamp(min(seen + timedelta(days=rng.randint(1, 25)), seen_by)),
            "amount": round(rng.uniform(60, 640), 2),
            "status": rng.choices(["paid", "denied", "pending"], weights=[82, 8, 10])[0]})
        data["model_scores"].append({"visit_id": visit, "score": round(min(1, max(0, _tendency(member) / 4 + rng.gauss(0, 0.12))), 3)})

    def reading(self, member: str, at: datetime, n: int):
        rng = self.rng
        self.data["wearable"].append({"reading_id": f"W-{self.tag}{n:05d}", "member_id": member, "taken_at": _stamp(at),
                                      "resting_hr": rng.randint(52, 96), "steps": rng.randint(900, 14000)})


def history() -> dict:
    m = _Maker(7, "H")
    rng = m.rng
    members = [f"M-{i:04d}" for i in range(1, PATIENTS + 1)]
    for member in members:
        born = datetime(1945, 1, 1) + timedelta(days=rng.randint(0, 29000))
        m.data["patients"].append({
            "member_id": member, "full_name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
            "birth_date": born.date().isoformat(), "phone": f"555-01{rng.randint(0, 99):02d}",
            "market": rng.choice(MARKETS)})
    for _ in range(720):
        at = START + timedelta(minutes=rng.randint(0, 90 * 24 * 60))
        m.care(at, _pick(rng, members), TODAY)
    for n in range(1800):
        at = START + timedelta(minutes=rng.randint(0, 91 * 24 * 60 - 1))
        m.reading(members[rng.randrange(80)], at, n)
    return m.data


def _new_day(seed: int, tag: str, day: int) -> tuple[_Maker, datetime]:
    m = _Maker(seed, tag)
    start = TODAY + timedelta(days=day)
    end = start + timedelta(days=1)
    for _ in range(40):
        member = f"M-{m.rng.randint(1, PATIENTS):04d}"
        m.care(start + timedelta(minutes=m.rng.randint(0, 8 * 60)), member, end + timedelta(days=2))
    for n in range(60):
        m.reading(f"M-{m.rng.randint(1, 80):04d}", start + timedelta(minutes=m.rng.randint(0, 1439)), n)
    return m, end + timedelta(days=2)


def claims_format_change() -> tuple[dict, datetime]:
    m, arrived = _new_day(11, "A", 0)
    for claim in m.data["claims"][::2]:
        claim["amount"] = f"${claim['amount'] + 1000:,.2f}"
        claim["status"] = {"paid": "PD", "denied": "DN", "pending": "PN"}[claim["status"]]
    return m.data, arrived


def visit_replay() -> tuple[dict, datetime]:
    m, arrived = _new_day(13, "B", 3)
    copies = [{**v, "visit_id": v["visit_id"] + "-R"} for v in m.data["visits"][:12]]
    m.data["visits"] += copies
    return m.data, arrived


def device_clock() -> tuple[dict, datetime]:
    m, arrived = _new_day(17, "C", 6)
    for reading in m.data["wearable"][:9]:
        reading["taken_at"] = _stamp(datetime.fromisoformat(reading["taken_at"]) + timedelta(days=365))
    for reading in m.data["wearable"][9:14]:
        reading["resting_hr"] = 0
    return m.data, arrived


DELIVERIES = {"claims_format": claims_format_change, "visit_replay": visit_replay, "device_clock": device_clock}
