"""Reads and writes the ten exports. Every refusal names the file and the line."""
import csv
import io
import json
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import NamedTuple

COLUMNS = {
    "users.csv": ("user_id", "name", "employee_id", "sso_id", "status"),
    "groups.csv": ("group", "member"),
    "security.csv": ("object_id", "type", "parent", "name", "default_security", "entries"),
    "walls.csv": ("wall_id", "workspace", "kind", "members", "active_from"),
    "directory.csv": ("employee_id", "upn", "status", "app_assigned"),
    "accounts.csv": ("name_id", "dms_user", "status"),
    "index.csv": ("doc_id", "status", "default_security", "entries", "exclude", "only", "copied_at"),
    "library_groups.csv": ("group", "user_id"),
}
FILE_NAMES = (*COLUMNS, "connector.json", "sync.jsonl")
LEVELS = ("none", "read", "read_write", "full")


class BadExport(ValueError):
    pass


class Sec(NamedTuple):
    """The security of one document, as the DMS holds it now or as the library copied it."""
    default: str
    entries: tuple = ()   # (kind, id, level)
    exclude: tuple = ()   # (kind, id)
    only: tuple = ()      # one tuple of (kind, id) for each "only these people" wall


@dataclass(frozen=True)
class User:
    id: str
    name: str
    employee: str
    sso_id: str
    active: bool


@dataclass(frozen=True)
class Obj:
    id: str
    type: str
    parent: str
    name: str
    default: str
    entries: tuple


@dataclass(frozen=True)
class Wall:
    id: str
    workspace: str
    kind: str
    members: tuple
    active_from: str


@dataclass(frozen=True)
class Person:
    employee: str
    upn: str
    active: bool
    assigned: bool


@dataclass(frozen=True)
class Account:
    name_id: str
    dms_user: str
    active: bool


@dataclass(frozen=True)
class Copy:
    doc: str
    status: str
    sec: Sec
    copied_at: str


@dataclass
class Bundle:
    users: dict[str, User]
    groups: dict[str, tuple]
    objects: dict[str, Obj]
    walls: list[Wall]
    directory: dict[str, Person]
    accounts: dict[str, Account]
    index: dict[str, Copy]
    library_groups: dict[str, frozenset]
    connector: dict
    log: list[dict] = field(default_factory=list)

    def copy(self) -> "Bundle":
        return replace(self, users=dict(self.users), groups=dict(self.groups), objects=dict(self.objects),
                       walls=list(self.walls), directory=dict(self.directory), accounts=dict(self.accounts),
                       index=dict(self.index), library_groups=dict(self.library_groups),
                       connector=dict(self.connector), log=list(self.log))


def when(text: str) -> datetime:
    t = datetime.fromisoformat(text.strip())
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def _principal(text: str) -> tuple[str, str]:
    kind, colon, name = text.strip().partition(":")
    kind, name = kind.strip().lower(), name.strip()
    if not colon or kind not in ("u", "g") or not name:
        raise BadExport(f'cannot read "{text.strip()}", expected u:user or g:GROUP')
    return kind, name.lower() if kind == "u" else name.upper()


def _members(text: str) -> tuple:
    return tuple(_principal(p) for p in text.split(";") if p.strip())


def _entries(text: str) -> tuple:
    out = []
    for part in text.split(";"):
        if part.strip():
            who, equals, level = part.partition("=")
            if not equals:
                raise BadExport(f'cannot read "{part.strip()}", expected g:GROUP=read')
            level = level.strip().lower()
            if level not in LEVELS:
                raise BadExport(f'unknown level "{level}", expected one of {", ".join(LEVELS)}')
            out.append((*_principal(who), level))
    return tuple(out)


def _choice(value: str, column: str, *allowed: str) -> str:
    value = value.lower()
    if value not in allowed:
        raise BadExport(f'{column} is "{value}", expected {" or ".join(allowed)}')
    return value


def _time(value: str) -> str:
    try:
        when(value)
    except ValueError:
        raise BadExport(f'cannot read the time "{value}"') from None
    return value


def _need(value: str, column: str) -> str:
    if not value:
        raise BadExport(f"{column} is empty")
    return value


def _rows(files: dict, name: str, make) -> list:
    text = files[name].lstrip("\ufeff")
    reader = csv.reader(io.StringIO(text, newline=""))
    out, head = [], None
    try:
        for cells in reader:
            if not any(c.strip() for c in cells):
                continue
            if head is None:
                head = [c.strip().lower() for c in cells]
                for column in COLUMNS[name]:
                    if column not in head:
                        raise BadExport(f"{name}: missing column {column}")
                continue
            row = dict.fromkeys(head, "") | {k: c.strip() for k, c in zip(head, cells, strict=False)}
            try:
                if len(cells) > len(head):
                    raise BadExport("more cells than columns")
                out.append((reader.line_num, make(row)))
            except BadExport as e:
                raise BadExport(f"{name} line {reader.line_num}: {e}") from None
    except csv.Error as e:
        raise BadExport(f"{name} line {reader.line_num}: {e}") from None
    if head is None:
        raise BadExport(f"{name}: missing column {COLUMNS[name][0]}")
    return out


def _unique(name: str, rows: list, key, label: str = "") -> dict:
    out = {}
    for line, row in rows:
        k = key(row)
        if k in out:
            raise BadExport(f"{name} line {line}: {label}{k} appears twice")
        out[k] = row
    return out


def _number(data: dict, key: str, where: str = "") -> None:
    v = data.get(key)
    if isinstance(v, bool) or not isinstance(v, int | float) or not 0 < v < 1e12:
        raise BadExport(f"connector.json: {where}{key} must be a number above 0")


def _connector(text: str) -> dict:
    try:
        c = json.loads(text.lstrip("\ufeff"))
    except (ValueError, RecursionError) as e:
        raise BadExport(f"connector.json: not valid JSON ({e})") from None
    if not isinstance(c, dict):
        raise BadExport("connector.json: expected one object")
    for key in ("service_user", "exported_at"):
        if not isinstance(c.get(key), str) or not c[key].strip():
            raise BadExport(f"connector.json: {key} is missing")
    if not isinstance(c.get("scope"), list) or not all(isinstance(s, str) for s in c["scope"]):
        raise BadExport("connector.json: scope must be a list of workspace ids")
    if not isinstance(c.get("held_back", []), list):
        raise BadExport("connector.json: held_back must be a list of workspace ids")
    if not isinstance(c.get("expand_nested_groups"), bool):
        raise BadExport("connector.json: expand_nested_groups must be true or false")
    _number(c, "permission_sync_hours")
    if not isinstance(c.get("full_library"), dict):
        raise BadExport("connector.json: full_library is missing")
    for key in ("documents", "page_size", "requests_per_minute"):
        _number(c["full_library"], key, "full_library.")
    try:
        _time(c["exported_at"])
    except BadExport as e:
        raise BadExport(f"connector.json: {e}") from None
    return {
        "service_user": c["service_user"].strip().lower(),
        "scope": [s.strip().upper() for s in c["scope"]],
        "held_back": [str(s).strip().upper() for s in c.get("held_back", [])],
        "expand_nested_groups": c["expand_nested_groups"],
        "permission_sync_hours": c["permission_sync_hours"],
        "full_library": {k: c["full_library"][k] for k in ("documents", "page_size", "requests_per_minute")},
        "exported_at": c["exported_at"].strip(),
    }


def _log(text: str) -> list[dict]:
    out = []
    for n, line in enumerate(text.lstrip("\ufeff").splitlines(), 1):
        if line.strip():
            try:
                event = json.loads(line)
            except (ValueError, RecursionError):
                raise BadExport(f"sync.jsonl line {n}: not valid JSON") from None
            if not isinstance(event, dict):
                raise BadExport(f"sync.jsonl line {n}: expected one object per line")
            for key in ("workspace", "from", "to", "document"):
                if key in event:
                    event[key] = str(event[key]).strip().upper()
            out.append(event)
    return out


def parse(files: dict[str, str]) -> Bundle:
    for name in FILE_NAMES:
        if name not in files:
            raise BadExport(f"{name} is missing")

    def user(r):
        return User(_need(r["user_id"], "user_id").lower(), r["name"] or r["user_id"], r["employee_id"].lower(),
                    r["sso_id"].lower(), _choice(r["status"], "status", "active", "disabled") == "active")

    def obj(r):
        kind = _choice(r["type"], "type", "workspace", "folder", "document")
        default = _choice(r["default_security"], "default_security", "public", "private", "inherit")
        entries = _entries(r["entries"])
        if kind == "workspace" and default == "inherit":
            raise BadExport("a workspace needs its own security, public or private")
        if default == "inherit" and entries:
            raise BadExport("an object that inherits cannot have entries of its own")
        if kind != "workspace":
            _need(r["parent"], "parent")
        return Obj(_need(r["object_id"], "object_id").upper(), kind, r["parent"].upper() if kind != "workspace" else "",
                   r["name"] or r["object_id"], default, entries)

    def wall(r):
        members = _members(r["members"])
        if not members:
            raise BadExport("the wall names nobody")
        return Wall(_need(r["wall_id"], "wall_id").upper(), _need(r["workspace"], "workspace").upper(),
                    _choice(r["kind"], "kind", "exclude", "only"), members, _time(r["active_from"]))

    def person(r):
        return Person(_need(r["employee_id"], "employee_id").lower(), _need(r["upn"], "upn").lower(),
                      _choice(r["status"], "status", "active", "disabled") == "active",
                      _choice(r["app_assigned"], "app_assigned", "yes", "no") == "yes")

    def account(r):
        return Account(_need(r["name_id"], "name_id").lower(), r["dms_user"].lower(),
                       _choice(r["status"], "status", "active", "suspended") == "active")

    def copy(r):
        only = tuple(_members(part) for part in r["only"].split("|") if part.strip())
        return Copy(_need(r["doc_id"], "doc_id").upper(), _choice(r["status"], "status", "ready", "pending", "failed"),
                    Sec(_choice(r["default_security"], "default_security", "public", "private"),
                        _entries(r["entries"]), _members(r["exclude"]), only), _time(r["copied_at"]))

    def in_group(r):
        return _need(r["group"], "group").upper(), _principal(r["member"])

    def in_library_group(r):
        return _need(r["group"], "group").upper(), _need(r["user_id"], "user_id").lower()

    users = _rows(files, "users.csv", user)
    _unique("users.csv", [x for x in users if x[1].employee], lambda u: u.employee, "employee ")
    object_rows = _rows(files, "security.csv", obj)
    objects = _unique("security.csv", object_rows, lambda o: o.id)
    for line, o in object_rows:
        if o.parent and o.parent not in objects:
            raise BadExport(f"security.csv line {line}: parent {o.parent} is not in the file")
        if o.parent and objects[o.parent].type == "document":
            raise BadExport(f"security.csv line {line}: parent {o.parent} is a document")
        seen, up = {o.id}, o.parent
        while up:
            if up in seen:
                raise BadExport(f"security.csv line {line}: {o.id} contains itself")
            seen.add(up)
            up = objects[up].parent if up in objects else ""
    walls = _rows(files, "walls.csv", wall)
    _unique("walls.csv", walls, lambda w: w.id)
    for line, w in walls:
        if w.workspace not in objects or objects[w.workspace].type != "workspace":
            raise BadExport(f"walls.csv line {line}: workspace {w.workspace} is not in security.csv")

    groups: dict[str, dict] = {}
    for _, (g, member) in _rows(files, "groups.csv", in_group):
        groups.setdefault(g, {})[member] = True
    library_groups: dict[str, set] = {}
    for _, (g, who) in _rows(files, "library_groups.csv", in_library_group):
        library_groups.setdefault(g, set()).add(who)

    connector = _connector(files["connector.json"])
    users_by_id = _unique("users.csv", users, lambda u: u.id)
    if connector["service_user"] not in users_by_id:
        raise BadExport(f"connector.json: service_user {connector['service_user']} is not in users.csv")
    for ws in connector["scope"]:
        if ws not in objects or objects[ws].type != "workspace":
            raise BadExport(f"connector.json: scope names {ws}, which is not a workspace in security.csv")
    return Bundle(
        users=users_by_id, groups={g: tuple(m) for g, m in groups.items()}, objects=objects,
        walls=[w for _, w in walls],
        directory=_unique("directory.csv", _rows(files, "directory.csv", person), lambda p: p.employee, "employee "),
        accounts=_unique("accounts.csv", _rows(files, "accounts.csv", account), lambda a: a.name_id),
        index=_unique("index.csv", _rows(files, "index.csv", copy), lambda c: c.doc),
        library_groups={g: frozenset(m) for g, m in library_groups.items()},
        connector=connector, log=_log(files["sync.jsonl"]))


def show_members(members: tuple) -> str:
    return "; ".join(f"{k}:{n}" for k, n in members)


def show_entries(entries: tuple) -> str:
    return "; ".join(f"{k}:{n}={level}" for k, n, level in entries)


def _csv(name: str, rows) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS[name])
    w.writerows(rows)
    return out.getvalue()


def user_row(u: User) -> tuple:
    return u.id, u.name, u.employee, u.sso_id, "active" if u.active else "disabled"


def object_row(o: Obj) -> tuple:
    return o.id, o.type, o.parent, o.name, o.default, show_entries(o.entries)


def wall_row(w: Wall) -> tuple:
    return w.id, w.workspace, w.kind, show_members(w.members), w.active_from


def person_row(p: Person) -> tuple:
    return p.employee, p.upn, "active" if p.active else "disabled", "yes" if p.assigned else "no"


def account_row(a: Account) -> tuple:
    return a.name_id, a.dms_user, "active" if a.active else "suspended"


def copy_row(c: Copy) -> tuple:
    return (c.doc, c.status, c.sec.default, show_entries(c.sec.entries), show_members(c.sec.exclude),
            " | ".join(show_members(m) for m in c.sec.only), c.copied_at)


def dump(b: Bundle) -> dict[str, str]:
    return {
        "users.csv": _csv("users.csv", map(user_row, b.users.values())),
        "groups.csv": _csv("groups.csv", ((g, f"{k}:{n}") for g, ms in b.groups.items() for k, n in ms)),
        "security.csv": _csv("security.csv", map(object_row, b.objects.values())),
        "walls.csv": _csv("walls.csv", map(wall_row, b.walls)),
        "directory.csv": _csv("directory.csv", map(person_row, b.directory.values())),
        "accounts.csv": _csv("accounts.csv", map(account_row, b.accounts.values())),
        "index.csv": _csv("index.csv", map(copy_row, b.index.values())),
        "library_groups.csv": _csv("library_groups.csv",
                                   ((g, u) for g, us in b.library_groups.items() for u in sorted(us))),
        "connector.json": json.dumps(b.connector, indent=2) + "\n",
        "sync.jsonl": "".join(json.dumps(e) + "\n" for e in b.log),
    }
