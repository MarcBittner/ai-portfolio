"""The invented world: employers, members, every claim with the day the plan learned of it, and the truth."""

import math
from datetime import date, timedelta

import numpy as np

Q_START, Q_END = date(2026, 7, 1), date(2026, 9, 30)
OCTOBER = date(2026, 10, 12)
TODAY = date(2026, 12, 31)
WAITS = {"0": Q_END, "1": date(2026, 10, 31), "2": date(2026, 11, 30), "3": date(2026, 12, 31), "6": date(2027, 3, 31)}
AS_OF = {**{f"w{k}": v for k, v in WAITS.items()}, "oct": OCTOBER, "final": date(2029, 1, 1)}
START = date(2025, 1, 1)
# medicine: days between infusions, units per infusion, hospital price per unit in cents
MEDICINES = {"A": (28, (30, 70), 18000), "B": (42, (15, 35), 42000), "C": (56, (80, 140), 7500)}
BUILD_HALF, EMPLOYERS, DEMO = 150, 300, 300


def months(day: date) -> float:
    return (day - START).days / 30.4


class World:
    def __init__(self, employers: int, seed: int):
        self.rng = np.random.default_rng(seed)
        self.employers = employers
        self.members, self.claims, self.notes = [], [], []
        self.truth = {}  # (member_id, due_day) -> true saving in cents, quarter infusions only
        self.local_number, self.no_saving = {}, set()
        self._claim = 0
        self._member = 0

    def claim(self, member, day, pos, units, paid, lag):
        self._claim += 1
        row = dict(claim_id=f"c{self._claim}", version=1, kind="original", member_id=member["member_id"], employer_id=member["employer_id"],
                   medicine=member["medicine"], infusion_day=day, received_day=day + timedelta(days=int(lag)), pos=pos, units=units, paid_cents=paid)
        self.claims.append(row)
        return row

    def lag(self, median: float, spread: float, top: int) -> int:
        return int(min(top, max(2, round(float(self.rng.lognormal(math.log(median), spread))))))

    def hospital_lag(self) -> int:
        return self.lag(50, 0.7, 300)

    def center_lag(self) -> int:
        return self.lag(18, 0.6, 200)

    def resend(self, first, price):
        later = first["received_day"] + timedelta(days=int(self.rng.integers(20, 80)))
        units = round(first["units"] * 1.12) + 1
        self.claims.append(dict(first, version=2, kind="reversal", received_day=later))
        self.claims.append(dict(first, version=3, kind="replacement", received_day=later, units=units, paid_cents=round(units * price)))

    def employer(self, employer_id: int, moved: int, no_saving: bool = False, stayers: dict | None = None):
        rng = self.rng
        plan = {}
        for name, (_, _, base) in MEDICINES.items():
            plan[name] = dict(price=base * float(rng.lognormal(0, 0.1)), drift=float(rng.uniform(0, 0.008)), ratio=float(rng.uniform(0.45, 0.75)))
        if no_saving:
            self.no_saving.add(employer_id)
            for p in plan.values():
                p["ratio"] = float(rng.uniform(1.02, 1.08))
        if stayers is None:
            stayers = dict(zip(MEDICINES, rng.multinomial(round(moved * float(rng.uniform(0.15, 0.7))), [0.5, 0.3, 0.2]), strict=True))
        needs = 4 if employer_id == DEMO else int(rng.integers(0, 4))
        medicines = [str(rng.choice(list(MEDICINES), p=[0.5, 0.3, 0.2])) for _ in range(moved)]
        medicines += [name for name, n in stayers.items() for _ in range(n)]
        medicines += ["A"] * needs
        for i, medicine in enumerate(medicines):
            self._member += 1
            rhythm, (lo, hi), _ = MEDICINES[medicine]
            p = plan[medicine]
            is_moved, is_needs = i < moved, i >= len(medicines) - needs
            move_day = date(2025, 3, 1) + timedelta(days=int(rng.integers(0, 520))) if is_moved else None
            member = dict(member_id=self._member, employer_id=employer_id, medicine=medicine, rhythm_days=rhythm, move_day=move_day,
                          needs_hospital=is_needs)
            self.members.append(member)
            self.local_number[self._member] = i + 1
            own = float(rng.lognormal(0, 0.12))
            units = int(rng.integers(lo, hi + 1))
            hosp_pos = int(rng.choice([19, 22]))
            cheap_pos = int(rng.choice([11, 12], p=[0.7, 0.3]))

            def hospital_price(day, p=p, own=own):
                return p["price"] * own * (1 + p["drift"]) ** months(day)

            def cheap_price(day, p=p, own=own):
                if no_saving:
                    return hospital_price(day) * p["ratio"]
                return p["price"] * p["ratio"] * (1 + p["drift"] / 2) ** months(day)

            if is_moved:
                for k in range(4, 0, -1):
                    day = move_day - timedelta(days=rhythm * k)
                    self.claim(member, day, hosp_pos, units, round(units * hospital_price(day)), self.hospital_lag())
                self._moved_infusions(member, units, hosp_pos, cheap_pos, hospital_price, cheap_price)
            else:
                day = START - timedelta(days=int(rng.integers(0, rhythm)))
                while day <= Q_END:
                    self.claim(member, day, hosp_pos, units, round(units * hospital_price(day)), self.hospital_lag())
                    day += timedelta(days=rhythm)

    def _moved_infusions(self, member, units, hosp_pos, cheap_pos, hospital_price, cheap_price):
        rng = self.rng
        k = 0
        while (due := member["move_day"] + timedelta(days=k * member["rhythm_days"])) <= Q_END:
            day = due + timedelta(days=int(rng.integers(0 if k == 0 else -4, 5)))
            k += 1
            if rng.random() < 0.05:
                units = max(1, round(units * float(rng.uniform(0.9, 1.12))))
            outcome = str(rng.choice(["cheap", "hospital", "missed", "both"], p=[0.86, 0.07, 0.05, 0.02]))
            truth = 0
            if outcome in ("cheap", "both"):
                price = cheap_price(day)
                paid = round(units * price)
                row = self.claim(member, day, cheap_pos, units, paid, self.center_lag())
                truth = round(units * hospital_price(day)) - paid
                if outcome == "cheap" and rng.random() < 0.03:
                    self.resend(row, price)
                    new = self.claims[-1]
                    truth = round(new["units"] * hospital_price(day)) - new["paid_cents"]
                if rng.random() < 0.01:
                    self.claims.append(dict(row))
                if outcome == "both":
                    truth = -paid
                    self.claim(member, day, hosp_pos, units, round(units * hospital_price(day)), self.hospital_lag())
                    if rng.random() < 0.6:
                        self.notes.append(dict(member_id=member["member_id"], infusion_day=day,
                                               noted_day=day + timedelta(days=int(rng.integers(2, 10))), note="reaction"))
            elif outcome == "hospital":
                self.claim(member, day, hosp_pos, units, round(units * hospital_price(day)), self.hospital_lag())
            elif rng.random() < 0.7:
                self.notes.append(dict(member_id=member["member_id"], infusion_day=day,
                                       noted_day=day + timedelta(days=int(rng.integers(3, 25))), note="missed"))
            if Q_START <= due <= Q_END:
                self.truth[(member["member_id"], due)] = truth

    def plant_demo_cases(self):
        """The four things the first report has to show: three late hospital bills and one bill sent again."""
        ids = {m["member_id"]: m for m in self.members if m["employer_id"] == DEMO and m["move_day"]}
        seen = {}
        for row in self.claims:
            if row["member_id"] in ids:
                seen.setdefault((row["member_id"], row["infusion_day"]), []).append(row)
        plain = [
            rows[0] for (member, day), rows in sorted(seen.items())
            if len(rows) == 1 and rows[0]["pos"] in (11, 12) and date(2026, 7, 5) <= day <= date(2026, 9, 5)
            and rows[0]["received_day"] <= OCTOBER and ids[member]["move_day"] <= day - timedelta(days=30)
        ]
        picked = list({row["member_id"]: row for row in plain}.values())[:4]
        arrivals = [date(2026, 10, 23), date(2026, 11, 9), date(2026, 11, 27)]
        for n, (row, arrives) in enumerate(zip(picked[:3], arrivals, strict=True)):
            hosp = self.claim(ids[row["member_id"]], row["infusion_day"], 22, row["units"], round(row["paid_cents"] * 1.8), 0)
            hosp["received_day"] = arrives
            due = min((d for (m, d) in self.truth if m == row["member_id"]), key=lambda d: abs((d - row["infusion_day"]).days))
            self.truth[(row["member_id"], due)] = -row["paid_cents"]
            if n == 0:
                self.notes.append(dict(member_id=row["member_id"], infusion_day=row["infusion_day"],
                                       noted_day=row["infusion_day"] + timedelta(days=1), note="reaction"))
        row = picked[3]
        later, units = date(2026, 11, 16), row["units"] + 6
        paid = round(row["paid_cents"] / row["units"] * units)
        self.claims.append(dict(row, version=2, kind="reversal", received_day=later))
        self.claims.append(dict(row, version=3, kind="replacement", received_day=later, units=units, paid_cents=paid))


def make(employers: int = EMPLOYERS, seed: int = 11, demo_seed: int = 5) -> World:
    world = World(employers, seed)
    sizes = np.exp(world.rng.uniform(math.log(4), math.log(61), employers)).astype(int).clip(4, 60)
    half = employers // 2
    per_half = max(1, round(employers / 60))
    empty = set(world.rng.choice(half, per_half, replace=False)) | set(half + world.rng.choice(employers - half, per_half, replace=False))
    for employer_id in range(employers):
        world.employer(employer_id, int(sizes[employer_id]), no_saving=employer_id in empty)
    # The demo employer has its own random stream, so the counted employers do not move when it changes.
    book, world.rng = world.rng, np.random.default_rng(demo_seed)
    world.employer(DEMO, 34, stayers={"A": 9, "B": 6, "C": 1})
    world.plant_demo_cases()
    world.rng = book
    return world
