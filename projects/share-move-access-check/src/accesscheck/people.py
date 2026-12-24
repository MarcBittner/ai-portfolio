"""People, nested groups, share permissions and files, read from small CSV files."""
import csv
import io
import re
from dataclasses import dataclass, field

from .acl import MANAGE, READ, WRITE, InputError

EVERYBODY = {"everyone", "nt authority\\authenticated users", "builtin\\users", "nt authority\\interactive"}
SERVER_ONLY = {"nt authority\\system", "builtin\\administrators", "creator owner", "nt service\\trustedinstaller"}
SHARE = {"read": READ, "change": READ | WRITE, "full control": READ | WRITE | MANAGE, "full": READ | WRITE | MANAGE}
MAX_PEOPLE = 3000


def short(name: str) -> str:
    return name.lower().split("\\")[-1]


def table(text: str, name: str, columns: list[str]) -> list[dict[str, str]]:
    plain = text.replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n").strip()
    try:
        rows = list(csv.reader(io.StringIO(plain), strict=False))
    except csv.Error:
        raise InputError(f"{name}: a value is too long. Look for a quotation mark that is not closed.") from None
    head = [c.strip().lower() for c in rows[0]] if rows else []
    if missing := [c for c in columns if c not in head]:
        raise InputError(f"{name}: the first line needs the columns {', '.join(columns)}. Missing: {', '.join(missing)}.")
    out = []
    for n, row in enumerate(rows[1:], 2):
        if not any(c.strip() for c in row):
            continue
        if len(row) != len(head):
            raise InputError(f"{name}, row {n}: {len(row)} values for {len(head)} columns. Put a text with commas in quotation marks.")
        if any(re.search(r"[\x00-\x1f\x7f\u2028\u2029]", c) for c in row):
            raise InputError(f"{name}, row {n}: a value holds a line break or a control character.")
        out.append(dict(zip(head, (c.strip() for c in row), strict=True)))
    return out


@dataclass
class Person:
    login: str
    name: str
    role: str
    new_login: str


@dataclass
class Group:
    name: str
    domain: bool
    parts: list[str] = field(default_factory=list)
    members: int = 0
    strangers: set[str] = field(default_factory=set)    # accounts in it that no list names


@dataclass
class File:
    path: str
    label: str
    text: str


class Directory:
    """Sets of people are whole numbers with one bit for each person, so a large share stays quick."""

    def __init__(self, people: str, groups: str):
        self.people: list[Person] = []
        self.off: dict[str, str] = {}
        for n, r in enumerate(table(people, "People", ["login", "name", "active", "new_login"]), 2):
            login, active = short(r["login"]), r["active"].lower()
            if not login or active not in ("yes", "no"):
                raise InputError(f"People, row {n}: a login is needed, and active must be yes or no.")
            if login in self.off or any(p.login == login for p in self.people):
                raise InputError(f"People, row {n}: {r['login']} is listed twice.")
            if active == "no":
                self.off[login] = r["name"]
            elif not re.fullmatch(r"[^\s@]+@[^\s@]+", r["new_login"]):
                raise InputError(f"People, row {n}: {r['name'] or login} has no Microsoft 365 sign-in in new_login.")
            else:
                self.people.append(Person(login, r["name"] or login, r.get("role", ""), r["new_login"]))
            if len(self.people) > MAX_PEOPLE:
                raise InputError(f"People: the page takes {MAX_PEOPLE} people at most.")
        if not self.people:
            raise InputError("People: nobody is active.")
        self.bit = {p.login: 1 << i for i, p in enumerate(self.people)}
        self.all = (1 << len(self.people)) - 1
        self.groups: dict[str, Group] = {}
        self._kinds: dict[str, str] = {}
        for n, r in enumerate(table(groups, "Groups", ["group", "where", "member"]), 2):
            key, domain = short(r["group"]), r["where"].lower() == "domain"
            if not key or not r["member"]:
                raise InputError(f"Groups, row {n}: a group and a member are needed.")
            if key in self.bit or key in self.off:
                raise InputError(f"Groups, row {n}: {r['group']} is also a person's login.")
            g = self.groups.setdefault(key, Group(r["group"].split("\\")[-1], domain))
            if g.domain != domain:
                raise InputError(f"Groups, row {n}: {r['group']} is in the domain in one row and on a server in another.")
            g.parts.append(short(r["member"]))
        self.unknown_members = sorted({p for g in self.groups.values() for p in g.parts} - set(self.bit) - set(self.off) - set(self.groups))
        for key, g in self.groups.items():
            g.members, g.strangers = self._walk(key)

    def _walk(self, key: str) -> tuple[int, set[str]]:
        seen, todo, bits, strangers = set(), [key], 0, set()
        while todo:
            k = todo.pop()
            if k in seen:
                continue
            seen.add(k)
            bits |= self.bit.get(k, 0)
            if k in self.groups:
                todo += self.groups[k].parts
            elif k not in self.bit and k not in self.off:
                strangers.add(k)
        return bits, strangers

    def kind(self, who: str) -> str:
        if who not in self._kinds:
            self._kinds[who] = self._kind(who)
        return self._kinds[who]

    def _kind(self, who: str) -> str:
        low = who.lower()
        if short(low) in self.groups:
            return "group" if self.groups[short(low)].domain else "server group"
        if low in SERVER_ONLY:
            return "server"
        if low in EVERYBODY or short(low) == "domain users":
            return "everybody"
        if short(low) in self.bit:
            return "person"
        if short(low) in self.off:
            return "switched off"
        return "no name" if re.fullmatch(r"s-1-[\d-]+", low) else "unknown"

    def members(self, who: str) -> int:
        kind = self.kind(who)
        if "group" in kind:
            return self.groups[short(who)].members
        return self.all if kind == "everybody" else self.bit.get(short(who), 0)

    def chain(self, login: str, who: str) -> list[str]:
        """The shortest way from a group down to a person: GG-AllStaff, GG-Finance."""
        ways, seen = [[short(who)]], set()
        while ways:
            way = ways.pop(0)
            if way[-1] == login:
                return [self.groups[k].name for k in way[:-1]]
            if way[-1] not in seen and way[-1] in self.groups:
                seen.add(way[-1])
                ways += [[*way, p] for p in self.groups[way[-1]].parts]
        return []

    def names(self) -> set[str]:
        return set(self.groups) | set(self.bit) | set(self.off) | {"domain users"}


def shares(text: str, d: Directory) -> list[tuple[str, str, int]]:
    out = []
    for n, r in enumerate(table(text, "Share permissions", ["folder", "who", "right"]), 2):
        if r["right"].lower() not in SHARE:
            raise InputError(f"Share permissions, row {n}: the right must be Read, Change or Full Control.")
        if d.kind(r["who"]) == "unknown":
            raise InputError(f"Share permissions, row {n}: {r['who']} is not in groups or people.")
        out.append((r["folder"].rstrip("\\"), r["who"], SHARE[r["right"].lower()]))
    return out


def files(text: str) -> list[File]:
    out = [File(r["file"], r["label"], r["text"]) for r in table(text, "Files", ["file", "label", "text"])]
    if len(out) > 2000:
        raise InputError("Files: the page takes 2,000 files at most.")
    return out
