"""Cuts one wrong answer down to the few export rows that still produce it, and takes the firm's names out."""
import re
from dataclasses import dataclass, replace

from .access import View
from .bundle import BadExport, Bundle, Sec, dump, parse

TABLES = ("objects", "users", "directory", "accounts", "index")


@dataclass
class Repro:
    bundle: Bundle
    person: str
    doc: str
    key: dict[str, str]     # name in the ticket -> name at the firm
    rows_before: int
    rows_after: int


def rows(b: Bundle) -> int:
    return sum(len(t.splitlines()) - 1 for n, t in dump(b).items() if n.endswith(".csv")) + len(b.log)


def _minimal(items: list, works) -> list:
    """Drops items in halves, then smaller parts, until no single one can go."""
    size = max(1, len(items) // 2)
    while items:
        i, dropped = 0, False
        while i < len(items):
            rest = items[:i] + items[i + size:]
            if works(rest):
                items, dropped = rest, True
            else:
                i += size
        if size == 1 and not dropped:
            break
        size = max(1, size // 2)
    return items


def shrink(b: Bundle, person: str, doc: str) -> Repro:
    want = View(b).compare(person, doc)
    if want[0] == "ok":
        raise ValueError("the DMS and the library agree on this person and document")
    before, launched = rows(b), View(b).in_scope(doc)

    def works(c: Bundle) -> bool:
        try:
            v = View(c)
            return c.connector["service_user"] in c.users and all(w.members for w in c.walls) \
                and person in v.employee and doc in v.documents and v.in_scope(doc) == launched \
                and v.compare(person, doc) == want
        except (KeyError, StopIteration):
            return False

    now = b.copy()
    now.connector["held_back"] = []

    def reduce(items: list, put) -> bool:
        nonlocal now

        def candidate(kept):
            c = now.copy()
            put(c, kept)
            return c

        kept = _minimal(items, lambda k: works(candidate(k)))
        if len(kept) < len(items):
            now = candidate(kept)
            return True
        return False

    def group_put(attr, make):
        def put(c, kept):
            out: dict = {}
            for g, m in kept:
                out.setdefault(g, []).append(m)
            setattr(c, attr, {g: make(ms) for g, ms in out.items()})
        return put

    def edit(attr, key, change):
        def put(c, kept):
            getattr(c, attr)[key] = change(getattr(c, attr)[key], tuple(kept))
        return put

    again = True
    while again:
        again = False
        for attr in TABLES:
            again |= reduce(list(getattr(now, attr).items()), lambda c, kept, a=attr: setattr(c, a, dict(kept)))
        again |= reduce([(g, m) for g, ms in now.groups.items() for m in ms], group_put("groups", tuple))
        again |= reduce([(g, u) for g, us in now.library_groups.items() for u in sorted(us)],
                        group_put("library_groups", frozenset))
        again |= reduce(now.walls, lambda c, kept: setattr(c, "walls", kept))
        again |= reduce(now.log, lambda c, kept: setattr(c, "log", kept))
        again |= reduce(now.connector["scope"], lambda c, kept: c.connector.update(scope=kept))
        for i, w in enumerate(now.walls):
            def members(c, kept, i=i, w=w):
                c.walls[i] = replace(w, members=tuple(kept))
            again |= reduce(list(w.members), members)
        for o in list(now.objects.values()):
            again |= reduce(list(o.entries), edit("objects", o.id, lambda x, kept: replace(x, entries=kept)))
        for d, copy in list(now.index.items()):
            for part in ("entries", "exclude", "only"):
                again |= reduce(list(getattr(copy.sec, part)), edit(
                    "index", d, lambda x, kept, p=part: replace(x, sec=x.sec._replace(**{p: kept}))))
    after = rows(now)
    out = _rename(now, person, doc)
    out.rows_before, out.rows_after = before, after
    same = parse(dump(out.bundle))
    if View(same).compare(out.person, out.doc) != want:
        raise BadExport("the small case does not give the same answer")
    return out


def _rename(b: Bundle, person: str, doc: str) -> Repro:
    names: dict[tuple, str] = {}
    key: dict[str, str] = {}

    def alias(kind: str, real: str) -> str:
        if not real:
            return ""
        if (kind, real) not in names:
            n = sum(k == kind for k, _ in names) + 1
            new = f"login-{n}@firm.example" if kind == "login" else f"{kind}-{n}"
            names[kind, real] = new
            key[new] = real
        return names[kind, real]

    service = b.connector["service_user"]

    def user(u):
        return "service-user" if u == service else alias("user", u)

    def who(k, n, *level):
        return (k, user(n) if k == "u" else alias("GROUP", n), *level)

    def many(items):
        return tuple(who(*i) for i in items)

    def obj(o):
        return alias({"document": "DOC", "workspace": "WORKSPACE", "folder": "FOLDER"}[b.objects[o].type], o)

    subject = alias("user" if person in b.users else "login", person)
    alias("DOC", doc)
    key["service-user"] = service
    log = []
    for e in b.log:
        kept = {k: e[k] for k in ("ts", "request_id", "op", "status", "code")
                if k in e and re.fullmatch(r"[\w.:+-]{1,64}", str(e[k]))}
        kept["workspace"] = obj(e["workspace"]) if e.get("workspace") in b.objects else ""
        if "from" in e:
            kept |= {"from": alias("DOC", doc), "to": alias("DOC", doc)}
        elif e.get("document") in b.objects:
            kept["document"] = obj(e["document"])
        log.append(kept)
    new = Bundle(
        users={user(u.id): replace(u, id=user(u.id), name=user(u.id), employee=alias("employee", u.employee),
                                   sso_id=alias("login", u.sso_id)) for u in b.users.values()},
        groups={alias("GROUP", g): many(ms) for g, ms in b.groups.items()},
        objects={obj(o.id): replace(o, id=obj(o.id), name=obj(o.id), parent=obj(o.parent) if o.parent else "",
                                    entries=many(o.entries)) for o in b.objects.values()},
        walls=[replace(w, id=alias("WALL", w.id), workspace=obj(w.workspace), members=many(w.members))
               for w in b.walls],
        directory={alias("employee", p.employee): replace(p, employee=alias("employee", p.employee),
                                                          upn=alias("login", p.upn)) for p in b.directory.values()},
        accounts={alias("login", a.name_id): replace(a, name_id=alias("login", a.name_id), dms_user=user(a.dms_user))
                  for a in b.accounts.values()},
        index={obj(d): replace(c, doc=obj(d), sec=Sec(c.sec.default, many(c.sec.entries), many(c.sec.exclude),
                                                      tuple(many(o) for o in c.sec.only)))
               for d, c in b.index.items()},
        library_groups={alias("GROUP", g): frozenset(user(u) for u in us) for g, us in b.library_groups.items()},
        connector=b.connector | {
            "service_user": "service-user", "scope": [obj(w) for w in b.connector["scope"]], "held_back": [],
            "permission_sync_hours": 1, "full_library": {"documents": 1, "page_size": 1, "requests_per_minute": 1}},
        log=log)
    return Repro(new, subject, alias("DOC", doc), key, 0, 0)
