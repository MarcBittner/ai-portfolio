"""Writes the invented seed CSVs. Same output every run."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

AS_OF = date(2027, 1, 4)
HERE = Path(__file__).parent / "seeds"
FIRST = ["Summit", "Harbor", "Ridgeline", "Iron", "Cedar", "Bluewater", "Northgate", "Prairie", "Granite", "Copper",
         "Lakeside", "Keystone", "Redwood", "Beacon", "Foothill", "Delta", "Anchor", "Pinnacle", "Orchard", "Canyon"]
SECOND = ["Mechanical", "Electric", "Plumbing", "Heating and Air", "Solar", "Facilities", "Industrial", "Rigging"]
SEGMENTS = [("Contractor", 0.6), ("Enterprise", 0.2), ("Trade school", 0.2)]
SLIPPING = {3: 0.35, 7: 0.5, 11: 0.45, 19: 0.6, 26: 0.55, 34: 0.4, 41: 0.65, 52: 0.5}


def write(name, header, rows):
    with open(HERE / f"{name}.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main():
    rng = random.Random(7)
    names = rng.sample([f"{a} {b}" for a in FIRST for b in SECOND], 60)
    accounts, usage, learners, tickets = [], [], [], []
    for i, name in enumerate(names, 1):
        code = f"A-{i:03d}"
        segment = rng.choices([s for s, _ in SEGMENTS], [w for _, w in SEGMENTS])[0]
        seats = rng.randint(60, 180) if segment == "Enterprise" else rng.randint(12, 70)
        arr = round(seats * rng.randint(280, 420), -2)
        renewal = AS_OF + timedelta(days=rng.randint(20, 75) if i in SLIPPING else rng.randint(15, 360))
        accounts.append([code, name, segment, arr, seats, renewal.isoformat()])
        keep = SLIPPING.get(i, 1.0)
        base = seats * rng.uniform(0.55, 0.8)
        for w in range(12, 0, -1):
            factor = keep if w <= 4 else 1.0
            active = max(1, round(base * factor * rng.uniform(0.92, 1.08)))
            taken = max(1, round(active * 0.35))
            passed = round(taken * rng.uniform(0.72, 0.9) * (0.8 if i in SLIPPING and w <= 4 else 1))
            usage.append([code, (AS_OF - timedelta(weeks=w)).isoformat(), active, round(active * 1.7 * factor), taken, passed])
        for n in range(1, seats + 1):
            last_login = AS_OF - timedelta(days=1 + min(139, int(rng.expovariate(1 / 30))))
            done = ""
            if rng.random() < 0.8 * (keep if i in SLIPPING else 1):
                done = (last_login - timedelta(days=rng.randint(0, 20))).isoformat()
            learners.append([f"{code}-L{n:03d}", code, last_login.isoformat(), done])
        for _ in range(rng.randint(3, 6) if i in SLIPPING else rng.randint(0, 2)):
            tickets.append([f"T-{len(tickets) + 1:04d}", code, (AS_OF - timedelta(days=rng.randint(1, 50))).isoformat(),
                            rng.choice(["high", "normal"]) if i in SLIPPING else "normal",
                            "open" if i in SLIPPING or rng.random() < 0.3 else "closed"])
    write("accounts", ["account_id", "account_name", "segment", "annual_value_usd", "seats", "renewal_on"], accounts)
    write("weekly_usage", ["account_id", "week_start", "active_learners", "modules_completed", "skill_checks_taken",
                           "skill_checks_passed"], usage)
    write("learners", ["learner_id", "account_id", "last_login_on", "last_completion_on"], learners)
    write("tickets", ["ticket_id", "account_id", "opened_on", "severity", "status"], tickets)


if __name__ == "__main__":
    HERE.mkdir(exist_ok=True)
    main()
