"""A generated warranty export: invented products and decisions, used to show the upload works."""
import csv
import datetime
import io
import random


def warranty_csv(rows: int = 2000, seed: int = 4) -> str:
    rng = random.Random(seed)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["case_id", "case_type", "decided_at", "decision", "facts", "channel"])
    day = datetime.date(2025, 1, 6)
    for i in range(rows):
        kind = rng.choice(["Battery pack", "Battery pack", "Motor", "Charger", "Frame"])
        proof, months, damage = rng.random() < 0.9, rng.randint(1, 30), rng.random() < 0.15
        facts = [f"Unit returned after {months} months.",
                 "Purchase receipt attached." if proof else "No receipt supplied.",
                 "Serial number is within the covered batch." if months <= 24 else "Sold more than two years ago."]
        if damage:
            facts.append("Corrosion or a broken seal found inside.")
        ok = proof and months <= 24 and not damage
        noise = {"Battery pack": 0.01, "Charger": 0.02, "Motor": 0.18, "Frame": 0.30}[kind]
        if rng.random() < noise:
            ok = not ok
        day += datetime.timedelta(days=rng.random() < 0.45)
        w.writerow([f"GEN-{i + 1:05d}", kind, day.isoformat(), "approve" if ok else "deny", " ".join(facts), rng.choice(["shop", "web", "phone"])])
    return out.getvalue()
