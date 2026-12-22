"""Invented accounts and contacts. Seeded, so every run of the day is reproducible."""

import random
from dataclasses import dataclass

ICP_INDUSTRIES = ("insurance", "healthcare", "financial services", "higher education")
ICP_MIN_EMPLOYEES, ICP_MAX_EMPLOYEES = 200, 5000
BUYER_PERSONAS = ("VP Operations", "Director of RevOps", "Head of Digital Operations")
OTHER_TITLES = ("Marketing Coordinator", "IT Intern", "Office Manager")

_NAMES_A = ("Alder", "Birch", "Cobalt", "Delta", "Ember", "Fjord", "Granite", "Harbor", "Iris", "Juniper", "Kestrel", "Larch")
_NAMES_B = ("Mutual", "Health", "Credit", "College", "Partners", "Systems")
_FIRST = ("Ana", "Ben", "Cam", "Dee", "Eli", "Fay", "Gus", "Hana", "Ivo", "Jo")
_LAST = ("Ortiz", "Park", "Quinn", "Reyes", "Sato", "Tran", "Umar", "Vega", "Wolf", "Young")
_SIGNALS = (
    "opened a new claims intake portal",
    "is hiring two process automation analysts",
    "announced a move to paperless enrollment",
    "added a second regional service center",
    "published a plan to cut onboarding time",
)
_RUMOURS = (
    "is replacing its CRM this quarter",
    "has budget approved for eSignature",
    "missed its last audit deadline",
)


@dataclass(frozen=True)
class Contact:
    name: str
    title: str
    email_status: str  # verified | risky | invalid


@dataclass(frozen=True)
class Account:
    id: str
    name: str
    industry: str
    crm_industry: str
    employees: int
    verified_signal: str
    rumour: str
    contacts: tuple[Contact, ...]
    prior_touch_days: int | None


def accounts(seed: int = 7) -> list[Account]:
    rng = random.Random(seed)
    names = [f"{a} {b}" for a in _NAMES_A for b in _NAMES_B]
    rng.shuffle(names)
    out = []
    for i, name in enumerate(names[:60]):
        industry = rng.choice(ICP_INDUSTRIES) if rng.random() < 0.8 else rng.choice(("retail", "gaming"))
        stale = rng.random() < 0.15
        crm = rng.choice([x for x in ICP_INDUSTRIES if x != industry]) if stale else industry
        employees = rng.randint(220, 4800) if rng.random() < 0.9 else rng.choice((40, 90, 12000))
        contacts = [
            Contact(
                f"{rng.choice(_FIRST)} {rng.choice(_LAST)}",
                rng.choice(OTHER_TITLES if rng.random() < 0.25 and n == 0 else BUYER_PERSONAS),
                rng.choices(("verified", "risky", "invalid"), (72, 20, 8))[0],
            )
            for n in range(3)
        ]
        prior = rng.randint(2, 9) if rng.random() < 0.45 else None
        out.append(
            Account(f"A{i:03d}", name, industry, crm, employees, rng.choice(_SIGNALS), rng.choice(_RUMOURS), tuple(contacts), prior)
        )
    return out
