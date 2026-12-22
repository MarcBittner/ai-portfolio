"""An invented 300-person company: the HR record, what each role should have, and what each system really holds."""

ROLES = {
    "Support Engineer": {
        "google": ["group:support", "group:all-staff"],
        "slack": ["channel:#support", "channel:#general"],
        "aws": ["role:logs-read"],
        "apps": ["app:Zendesk"],
    },
    "Data Engineer": {
        "google": ["group:data", "group:all-staff"],
        "slack": ["channel:#data", "channel:#general"],
        "aws": ["role:prod-data-read"],
        "apps": ["app:Snowflake"],
    },
    "Platform Engineer": {
        "google": ["group:platform", "group:all-staff"],
        "slack": ["channel:#platform", "channel:#general"],
        "aws": ["role:prod-admin"],
        "apps": ["app:Datadog"],
    },
    "Product Designer": {
        "google": ["group:design", "group:all-staff"],
        "slack": ["channel:#design", "channel:#general"],
        "aws": [],
        "apps": ["app:Figma"],
    },
}

SEATS = {"Figma": 1, "Zendesk": 6, "Snowflake": 6, "Datadog": 6, "Linear": 10}

# name: (role the HR system says today, location, manager, HR status)
PEOPLE = {
    "Ines Duarte": ("Support Engineer", "Lisbon", "Noor Haddad", "active"),
    "Tomas Reyes": ("Platform Engineer", "Mexico City", "Noor Haddad", "left"),
    "Priya Raman": ("Data Engineer", "Bengaluru", "Ada Mwangi", "active"),
    "Sam Okafor": ("Support Engineer", "Lagos", "Noor Haddad", "active"),
    "Lena Fischer": ("Product Designer", "Berlin", "Ada Mwangi", "active"),
    "Marco Bianchi": ("Support Engineer", "Milan", "Noor Haddad", "active"),
    "Kenji Sato": ("Product Designer", "Osaka", "Ada Mwangi", "active"),
    "Rosa Lima": ("Support Engineer", "Recife", "Noor Haddad", "left"),
}
APPROVERS = ["Noor Haddad", "Ada Mwangi"]


def email(name: str) -> str:
    return name.lower().replace(" ", ".") + "@example.com"


def role_facts(role: str) -> set[tuple[str, str]]:
    r = ROLES[role]
    facts = {("google", "account"), ("slack", "account"), ("device", "enrolled"), ("device", "unlocked")}
    for system in ("google", "slack", "aws"):
        facts |= {(system, f) for f in r[system]}
    return facts | {("licenses", a) for a in r["apps"]}


def starting_facts() -> dict[str, set[tuple[str, str]]]:
    """What the systems hold before any automation runs, including the gaps it has to find."""
    signed_in = {("google", "sessions"), ("google", "mfa-device")}
    facts = {n: role_facts(p[0]) | signed_in for n, p in PEOPLE.items()}
    facts["Ines Duarte"] = set()  # hired in HR, nothing provisioned
    facts["Priya Raman"] = role_facts("Support Engineer") | signed_in  # HR already shows the new role
    facts["Tomas Reyes"] |= {("google", "drive-files")}
    facts["Lena Fischer"] -= {("licenses", "app:Figma")}
    facts["Rosa Lima"] = {("slack", "account"), ("slack", "channel:#support"), ("licenses", "app:Zendesk")}
    return facts


IDLE_DAYS = {("Kenji Sato", "Figma"): 94}
