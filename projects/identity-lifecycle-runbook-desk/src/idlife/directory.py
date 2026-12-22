"""Invented tenant: an HR feed, a role model, Entra ID users and IAM Identity Center assignments."""

import random
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

TODAY = date(2027, 1, 11)
STALE_DAYS = 90
INSTANCE_ARN = "arn:aws:sso:::instance/ssoins-EXAMPLE"

ACCOUNTS = {
    "shared-services": "111111111111",
    "mission-apps-prod": "222222222222",
    "mission-apps-test": "333333333333",
    "security-tooling": "444444444444",
}
PRIVILEGED = {"AdministratorAccess", "SecurityAdmin"}

# role -> (Entra groups, [(permission set, account)])
ROLES = {
    "service-desk": (["all-staff", "helpdesk"], [("ReadOnly", "shared-services")]),
    "application-engineer": (
        ["all-staff", "app-dev"],
        [("Developer", "mission-apps-test"), ("ReadOnly", "mission-apps-prod")],
    ),
    "platform-engineer": (
        ["all-staff", "platform-ops"],
        [("PowerUser", "shared-services"), ("AdministratorAccess", "mission-apps-test")],
    ),
    "security-analyst": (["all-staff", "soc"], [("SecurityAdmin", "security-tooling"), ("ReadOnly", "mission-apps-prod")]),
    "programme-manager": (["all-staff", "programme-office"], []),
}
ROLE_WEIGHTS = [20, 30, 15, 10, 25]
FIRST = "Ana Bram Cleo Dario Elin Femke Goran Hana Ivo Jutta Kaan Lena Mats Nadia Oren Pia Rui Sana Timo Vera".split()  # noqa: SIM905
LAST = "Aalto Berg Costa Dumont Ekdahl Ferrari Gruber Holm Ionescu Jansen Kowal Lind Moreau Novak Orlov Peeters".split()  # noqa: SIM905


@dataclass
class Identity:
    id: str
    name: str
    kind: str
    hr_status: str
    role: str
    end_date: date | None = None
    enabled: bool = True
    exists: bool = True
    groups: list[str] = field(default_factory=list)
    assignments: list[tuple[str, str]] = field(default_factory=list)
    last_used: dict[str, date] = field(default_factory=dict)

    @property
    def upn(self) -> str:
        return f"{self.name.lower().replace(' ', '.')}.{self.id[1:]}@example.org"


def from_record(record: dict) -> Identity:
    """Build an identity from its JSON form (dates as ISO strings, assignments as pairs)."""
    data = dict(record)
    data["end_date"] = date.fromisoformat(data["end_date"]) if data.get("end_date") else None
    data["assignments"] = [tuple(a) for a in data.get("assignments", [])]
    data["last_used"] = {k: date.fromisoformat(v) for k, v in data.get("last_used", {}).items()}
    return Identity(**data)


def to_record(p: Identity) -> dict:
    data = asdict(p)
    data["end_date"] = p.end_date.isoformat() if p.end_date else None
    data["assignments"] = [list(a) for a in p.assignments]
    data["last_used"] = {k: v.isoformat() for k, v in p.last_used.items()}
    return data


def key(assignment: tuple[str, str]) -> str:
    return f"{assignment[0]}@{assignment[1]}"


def build(size: int = 2400, seed: int = 7) -> dict[str, Identity]:
    rng = random.Random(seed)
    people: dict[str, Identity] = {}
    roles = list(ROLES)
    for n in range(1, size + 1):
        role = rng.choices(roles, ROLE_WEIGHTS)[0]
        kind = "interim consultant" if rng.random() < 0.18 else "staff"
        groups, assignments = ROLES[role]
        p = Identity(
            id=f"E{n:05d}",
            name=f"{rng.choice(FIRST)} {rng.choice(LAST)}",
            kind=kind,
            hr_status="active",
            role=role,
            end_date=TODAY + timedelta(days=rng.randint(30, 400)) if kind != "staff" else None,
            groups=list(groups),
            assignments=list(assignments),
        )
        p.last_used = {key(a): TODAY - timedelta(days=rng.randint(0, 45)) for a in p.assignments}

        draw = rng.random()
        if draw < 0.012:  # leaver still holding access
            p.hr_status = "left"
            p.end_date = TODAY - timedelta(days=rng.randint(1, 60))
        elif draw < 0.022:  # joiner not yet provisioned
            p.hr_status = "joining"
            p.exists, p.enabled, p.groups, p.assignments, p.last_used = False, False, [], [], {}
        elif draw < 0.040:  # mover who kept the old role's access
            old = rng.choice([r for r in roles if r != role])
            p.groups = sorted(set(ROLES[old][0]))
            p.assignments = list(ROLES[old][1])
            p.last_used = {key(a): TODAY - timedelta(days=rng.randint(10, 80)) for a in p.assignments}
        elif draw < 0.048:  # standing admin nobody uses
            extra = ("AdministratorAccess", "mission-apps-prod")
            p.assignments.append(extra)
            p.last_used[key(extra)] = TODAY - timedelta(days=rng.randint(STALE_DAYS + 5, 300))
        people[p.id] = p
    return people
