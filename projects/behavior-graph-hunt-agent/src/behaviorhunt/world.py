"""Thirty seeded days of activity for a fictional company. Nothing here is real."""

import random
from dataclasses import asdict, dataclass

DAYS = 30
WINDOW_START = 28

TEAMS = {
    "engineering": (["dana", "omar", "li", "sofia"], ["source-repo", "ci-pipeline", "issue-tracker", "cloud-console"], "git"),
    "finance": (["priya", "marcus", "ines"], ["ledger", "payroll", "invoice-share", "bank-portal"], "excel"),
    "support": (["kofi", "ana", "jules"], ["ticket-desk", "crm", "knowledge-base"], "browser"),
    "it": (["noor", "viktor"], ["identity-admin", "backup-vault", "cloud-console", "secrets-vault"], "ssh"),
}

# Ground truth for the detection backtest. The hunt itself never reads it.
INTRUSION = {("priya", 29)}


@dataclass(frozen=True)
class Event:
    id: str
    day: int
    hour: int
    user: str
    team: str
    action: str
    target: str
    country: str
    device: str
    mb: int

    def dict(self) -> dict:
        return asdict(self)


def team_of(user: str) -> str:
    return next(t for t, (users, _, _) in TEAMS.items() if user in users)


def build(seed: int = 7) -> list[Event]:
    rng = random.Random(seed)
    rows: list[tuple] = []

    def add(day, hour, user, action, target, mb=0, country="US", device=None):
        rows.append((day, hour, user, team_of(user), action, target, country, device or f"{user}-laptop", mb))

    for day in range(1, DAYS + 1):
        for users, resources, tool in TEAMS.values():
            for user in users:
                travelling = user == "ana" and day >= WINDOW_START
                country = "PT" if travelling else "US"
                add(day, rng.choice([8, 9]), user, "login", "sso", country=country)
                add(day, rng.choice([9, 10]), user, "process", tool, country=country)
                for resource in resources:
                    # The first days touch everything so the baseline has no accidental gaps.
                    if day <= 3 or rng.random() < 0.7:
                        add(day, rng.randint(9, 17), user, "read", resource, rng.randint(5, 40), country=country)
        if day % 7 == 0:
            add(day, 2, "noor", "read", "backup-vault", 900)

    # Benign: the whole engineering team picks up a new service in the same week.
    for i, user in enumerate(TEAMS["engineering"][0]):
        for day in range(WINDOW_START, DAYS + 1):
            add(day, 10 + i, user, "read", "vector-store", rng.randint(10, 40))
    # Benign: one person starts using one new thing during normal hours.
    add(22, 14, "kofi", "read", "invoice-share", 6)
    # The intrusion: a valid session, the usual laptop, no malware, nothing a signature would match.
    add(29, 2, "priya", "login", "sso")
    add(29, 2, "priya", "read", "secrets-vault", 3)
    add(29, 2, "priya", "read", "source-repo", 640)
    add(29, 3, "priya", "process", "archiver")
    add(29, 3, "priya", "read", "ledger", 410)
    add(29, 3, "priya", "read", "payroll", 280)

    rows.sort(key=lambda r: (r[0], r[1], r[2], r[5]))
    return [Event(f"E{i:04d}", *r) for i, r in enumerate(rows, 1)]


EVENTS = build()
BY_ID = {e.id: e for e in EVENTS}
USERS = [u for users, _, _ in TEAMS.values() for u in users]
