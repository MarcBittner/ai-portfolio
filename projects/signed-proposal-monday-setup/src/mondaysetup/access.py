"""Who can in the end open which client folder. A grant on a folder reaches everything below it."""

from dataclasses import dataclass, field

ROOT = "Clients"
GROUPS = ["Animals", "Arts", "Churches", "Food and shelter", "Health", "Land", "Schools", "Youth"]
LEADERS = {"You", "Morgan"}  # already on the top folder
# The clients already served: name, group, who is on the client's own folder. All made up.
CLIENTS = [
    ("Marrowstone Day School", "Schools", ("Noor", "Andre")),
    ("Pellingham Academy", "Schools", ("Keiko", "Jonah")),
    ("Wrenhollow Family Shelter", "Food and shelter", ("Marisol", "Andre")),
    ("Kettleby Pantry", "Food and shelter", ("Priya", "Jonah")),
    ("Duskmoor Theatre", "Arts", ("Keiko",)),
    ("Saltreed Conservancy", "Land", ("Tobias",)),
    ("Hollin Youth Trust", "Youth", ("Felix", "Priya")),
    ("Elmgate Church", "Churches", ("Noor", "Keiko")),
    ("Bramble Paw Rescue", "Animals", ("Felix",)),
    ("Oakrill Care Fund", "Health", ("Marisol", "Tobias")),
]


def existing_grants() -> dict[str, set[str]]:
    grants = {ROOT: set(LEADERS)}
    for name, group, people in CLIENTS:
        grants[f"{ROOT}/{group}/{name}"] = set(people)
    return grants


def effective(grants: dict[str, set[str]], path: str) -> dict[str, str]:
    """person -> the folder whose grant lets them in (the nearest one)."""
    parts = path.split("/")
    found: dict[str, str] = {}
    for depth in range(len(parts), 0, -1):
        where = "/".join(parts[:depth])
        for person in grants.get(where, ()):
            found.setdefault(person, where)
    return found


def folder_path(words: str) -> str | None:
    name = words.strip().lower().removeprefix("the ").removesuffix(" folder").strip()
    if name == ROOT.lower():
        return ROOT
    return next((f"{ROOT}/{g}" for g in GROUPS if g.lower() == name), None)


def client_folders() -> list[tuple[str, str]]:
    """(client, folder) for every existing client folder and its Payroll folder."""
    return [(name, f"{ROOT}/{group}/{name}{sub}") for name, group, _ in CLIENTS for sub in ("", "/Payroll")]


@dataclass
class Plan:
    path: str
    payroll: bool
    may_open: dict[str, str | None] = field(default_factory=dict)  # None: granted on this folder itself
    opened: list[dict] = field(default_factory=list)
    refused: bool = False


def plan(client: str, group: str, team: list[dict], wider: list[dict]) -> Plan:
    """The folder for a new client with the team on it, plus whatever wider grants the papers ask for."""
    path = f"{ROOT}/{group}/{client}"
    before = existing_grants()
    after = existing_grants()
    after[path] = {member["name"] for member in team}
    for request in wider:
        after.setdefault(folder_path(request["folder"]), set()).add(request["person"])
    opened = []
    for other, folder in client_folders():
        for person, via in effective(after, folder).items():
            if person not in effective(before, folder):
                opened.append({"person": person, "client": other, "folder": folder, "through": via})
    inside = effective(after, path)
    may_open = {p: (None if via == path else via) for p, via in sorted(inside.items())}
    payroll = any(member["role"] == "payroll" for member in team)
    return Plan(path, payroll, may_open, opened, bool(opened))
