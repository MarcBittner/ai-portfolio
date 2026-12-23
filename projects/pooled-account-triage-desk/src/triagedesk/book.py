"""An invented enterprise book, the same on every start."""
import random

PRODUCTS = ["Chat assistant", "Coding agent", "API", "Voice", "Image generation"]

VOICE = [
    "Admins do not know how to roll seats out past the first team.",
    "Security review is stalling the wider rollout; they want data handling answers.",
    "Non-developers say they do not know what to ask it.",
    "They want usage reporting by department to defend the budget.",
    "Developers like the coding agent but want guidance on reviewing its changes.",
    "Single sign-on and seat provisioning are still done by hand.",
]

_FIRST = ["Alder", "Basalt", "Cobalt", "Delta", "Ember", "Fjord", "Granite", "Harbor", "Iris", "Juniper", "Kestrel",
          "Larch", "Meridian", "Nimbus", "Onyx", "Pioneer", "Quarry", "Ridge", "Sable", "Tundra"]
_SECOND = ["Freight", "Health", "Capital", "Foods", "Robotics", "Insurance", "Energy", "Media", "Labs", "Retail",
           "Logistics", "Legal", "Aerials", "Water", "Transit", "Bio"]


def _usage(rng: random.Random, seats: int, shape: str) -> list[int]:
    level = {"full": 0.93, "low": 0.22, "falling": 0.68, "steady": 0.62}[shape]
    out = []
    for week in range(8):
        drift = -0.055 * week if shape == "falling" else 0.004 * week
        out.append(max(1, min(seats, round(seats * (level + drift + rng.uniform(-0.025, 0.025))))))
    return out


def build(count: int = 240, seed: int = 11) -> list[dict]:
    rng = random.Random(seed)
    names = [f"{a} {b}" for a in _FIRST for b in _SECOND]
    rng.shuffle(names)
    accounts = []
    for i, name in enumerate(names[:count]):
        shape = rng.choices(["steady", "full", "low", "falling"], [55, 14, 17, 14])[0]
        seats = rng.choice([50, 80, 120, 200, 350, 500, 900, 1500])
        products = ["Chat assistant"] + [p for p in PRODUCTS[1:] if rng.random() < 0.3]
        accounts.append({
            "id": f"A{i + 1:03d}",
            "name": name,
            "arr": seats * rng.choice([240, 300, 360]),
            "seats": seats,
            "weekly_active": _usage(rng, seats, shape),
            "products": products,
            "renewal_days": rng.randint(12, 360),
            "open_tickets": rng.choices([0, 1, 2, 3, 6, 9], [40, 25, 15, 10, 6, 4])[0],
            "sponsor_left": rng.random() < 0.05,
            "days_since_touch": rng.randint(3, 160),
            "note": rng.choice(VOICE) if rng.random() < 0.42 else None,
        })
    return accounts
