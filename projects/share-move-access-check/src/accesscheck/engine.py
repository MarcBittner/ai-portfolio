"""Who can open which files today, who could after the move, and which groups give the same access."""
import re
from dataclasses import dataclass, field

from .acl import MANAGE, READ, WRITE, Folder, InputError, parse
from .people import Directory, File, files, shares, short

LEVELS = {1: "Read", 2: "Contribute", 3: "Full Control"}
WIDE = 0.9
MAX_UNITS = 600
SHOWN = 60


@dataclass
class Access:
    """One set of people for each right."""
    read: int = 0
    write: int = 0
    manage: int = 0

    def at_least(self, level: int) -> int:
        return (self.read, self.read & self.write, self.read & self.write & self.manage)[level - 1]

    def level(self, bit: int) -> int:
        return next((n for n in (3, 2, 1) if self.at_least(n) & bit), 0)

    def same(self, other: "Access") -> bool:
        return all(self.at_least(n) == other.at_least(n) for n in LEVELS)


@dataclass
class Grant:
    who: str
    level: int
    members: int
    new: bool = False


@dataclass
class Unit:
    """A folder whose permissions differ from the folder above it."""
    folder: Folder
    parent: "Unit | None"
    today: Access
    wide: bool = False
    target: Access = field(default_factory=Access)
    after: Access = field(default_factory=Access)
    grants: list[Grant] = field(default_factory=list)
    unique: bool = True
    files: list[File] = field(default_factory=list)

    @property
    def path(self) -> str:
        return self.folder.path


def ntfs(folder: Folder, d: Directory) -> Access:
    """Windows goes down the entries in the order they are listed. For each right, the first entry that names it decides."""
    out = Access()
    for right, name in ((READ, "read"), (WRITE, "write"), (MANAGE, "manage")):
        decided = allowed = 0
        for e in folder.entries:
            if e.files and e.mask & right:
                new = d.members(e.who) & ~decided
                decided |= new
                allowed |= 0 if e.deny else new
        setattr(out, name, allowed)
    return out


def under(path: str, top: str) -> bool:
    return path.lower() == top.lower() or path.lower().startswith(top.lower() + "\\")


def share_limit(path: str, shared: list[tuple[str, str, int]], d: Directory) -> Access:
    ways = [s for s in shared if under(path, s[0])]
    if not ways:
        raise InputError(f"Share permissions: no share covers {path}.")
    out = Access()
    for _, who, mask in ways:
        m = d.members(who)
        out.read |= m if mask & READ else 0
        out.write |= m if mask & WRITE else 0
        out.manage |= m if mask & MANAGE else 0
    return out


def above(path: str) -> str:
    return path.rpartition("\\")[0].lower()


class Wave:
    def __init__(self, inputs: dict[str, str]):
        self.d = d = Directory(inputs["people"], inputs["groups"])
        self.shared = shares(inputs["shares"], d)
        self.folders = parse(inputs["icacls"], d.names())
        self.units: list[Unit] = []
        self.unit_of: dict[str, Unit] = {}
        self._units()
        for f in files(inputs["files"]):
            self._place(f)
        for u in self.units:
            u.wide = any(f.label.lower().endswith("confidential") for f in u.files) and u.today.read.bit_count() >= WIDE * len(d.people)

    def _units(self) -> None:
        limits: dict[tuple, Access] = {}
        seen: dict[tuple, Access] = {}
        # Folders come parent first, whatever the order of the paste.
        for f in sorted(self.folders, key=lambda f: f.path.count("\\")):
            up = above(f.path)
            while up and up not in self.unit_of:
                up = above(up)
            parent = self.unit_of.get(up)
            # Most folders repeat the entries of the one above, so each list of entries is worked out once.
            covering = tuple(i for i, s in enumerate(self.shared) if under(f.path, s[0]))
            if covering not in limits or not covering:
                limits[covering] = share_limit(f.path, self.shared, self.d)
            rules = tuple((e.who, e.mask, e.deny, e.files) for e in f.entries)
            if rules not in seen:
                seen[rules] = ntfs(f, self.d)
            limit, own = limits[covering], seen[rules]
            today = Access(own.read & limit.read, own.write & limit.write, own.manage & limit.manage)
            if parent and not f.own and today.same(parent.today):
                self.unit_of[f.path.lower()] = parent
                continue
            u = self.unit_of[f.path.lower()] = Unit(f, parent, today)
            self.units.append(u)
            if len(self.units) > MAX_UNITS:
                raise InputError(f"icacls: more than {MAX_UNITS} folders have permissions of their own. Check the share in parts.")
        self.units.sort(key=lambda u: u.path.lower().split("\\"))

    def _place(self, f: File) -> None:
        up = f.path.lower()
        while up and up not in self.unit_of:
            up = above(up)
        if not up:
            raise InputError(f"Files: {f.path or 'an empty path'} is not in a folder of the icacls output.")
        self.unit_of[up].files.append(f)

    def decide(self, mode: str, decisions: dict[str, str]) -> None:
        wanted = {k.lower(): v for k, v in decisions.items()}
        for u in self.units:
            u.grants = []
            t = u.today
            if u.wide and wanted.get(u.path.lower()) == "limit":
                keep = t.at_least(2)
                t = Access(keep, keep, t.manage & keep)
            u.target = t
        for u in sorted(self.units, key=lambda u: u.path.count("\\")):
            if mode == "copy":
                u.unique, u.grants = u.folder.own or not u.parent, self._copied(u)
            else:
                u.unique = not u.parent or not u.target.same(u.parent.target)
                u.grants = self._planned(u) if u.unique else []
            u.after = self._result(u.grants) if u.unique else u.parent.after

    def _result(self, grants: list[Grant]) -> Access:
        out = Access()
        for g in grants:
            out.read |= g.members
            out.write |= g.members if g.level > 1 else 0
            out.manage |= g.members if g.level > 2 else 0
        return out

    def _copied(self, u: Unit) -> list[Grant]:
        """Each allow entry becomes a grant. A deny entry, the share's own limit and "folder only" have no place in SharePoint."""
        out: list[Grant] = []
        for e in u.folder.entries:
            if e.deny or not e.mask or self.d.kind(e.who) not in ("group", "person", "everybody"):
                continue
            level = 3 if e.mask & MANAGE else 2 if e.mask & WRITE else 1
            out.append(Grant(e.who, level, self.d.members(e.who)))
        return out

    def _planned(self, u: Unit) -> list[Grant]:
        """Groups that already fit exactly, then one new group for the people they leave out. Never a single person."""
        out: list[Grant] = []
        named = {e.who.lower().split("\\")[-1] for e in u.folder.entries}
        for level in (3, 2, 1):
            may = u.target.at_least(level)
            left = may & ~(u.target.at_least(level + 1) if level < 3 else 0)
            fits = [(k, g) for k, g in self.d.groups.items() if g.domain and g.members and not g.strangers and not g.members & ~may]
            chosen: list[Grant] = []
            while left and fits:
                key, best = max(fits, key=lambda x: ((x[1].members & left).bit_count(), x[0] in named, -x[1].members.bit_count(), x[1].name))
                if not best.members & left:
                    break
                chosen.append(Grant(best.name, level, best.members))
                left &= ~best.members
                fits = [f for f in fits if f[0] != key]
            if left:
                chosen.append(Grant(self._new_name(u.path, level), level, left, new=True))
            out += chosen
        return out

    def _new_name(self, path: str, level: int) -> str:
        words = [re.sub(r"[^A-Za-z0-9]+", "", w) for w in path.split("\\")[1:]]
        base = "SP-" + ("-".join(w for w in words if w)[:46] or "Files") + "-" + {1: "Read", 2: "Edit", 3: "Owner"}[level]
        taken = set(self.d.groups) | {g.who.lower() for u in self.units for g in u.grants if g.new}
        name, n = base, 2
        while name.lower() in taken:
            name, n = f"{base}-{n}", n + 1
        return name

    def explain(self, u: Unit, login: str) -> dict:
        d, bit = self.d, self.d.bit[login]
        name = d.people[bit.bit_length() - 1].name
        today = self._why_today(u, login, bit, name)
        after = []
        home = u
        while not home.unique and home.parent:
            home = home.parent
        if home is not u:
            after.append(f"The folder takes its permissions from {home.path}.")
        best = home.after.level(bit)
        for g in home.grants:
            if best and g.level == best and g.members & bit:
                way = " in ".join(reversed(d.chain(login, g.who))) if not g.new else g.who
                after.append(f"{g.who.split(chr(92))[-1]} gets {LEVELS[g.level]}" + (f", and {name} is in {way}." if way else "."))
                break
        if not best:
            after.append(f"No group with access has {name} in it.")
        now, then = u.today.level(bit), u.after.level(bit)
        if then > now:
            after += self._lost_rule(u, bit)
        if then < now and then < u.target.level(bit):
            lost = [e for e in u.folder.entries if not e.deny and d.kind(e.who) == "server group" and d.members(e.who) & bit]
            after += [f"{e.who} exists only on the file server, so the entry has nobody to go to in Microsoft 365." for e in lost]
        elif then < now:
            after.append("The owner closed this folder to people who only read it.")
        return {"folder": u.path, "login": login, "name": name, "today": today, "after": after}

    def _why_today(self, u: Unit, login: str, bit: int, name: str) -> list[str]:
        d, out = self.d, []
        own, limit = ntfs(u.folder, d), share_limit(u.path, self.shared, d)
        right = WRITE if own.read & own.write & bit else READ
        for e in u.folder.entries:
            if e.files and e.mask & right and d.members(e.who) & bit:
                way = " in ".join(reversed(d.chain(login, e.who)))
                out.append(f"{'Denied' if e.deny else 'Allowed'} by {e.text}" + (f", because {name} is in {way}." if way else "."))
                break
        else:
            seen = [e for e in u.folder.entries if not e.deny and e.mask & READ and d.members(e.who) & bit]
            out.append(f"{seen[0].text} lets {name} see the list of files, but not open one." if seen else f"No entry on the folder names {name} or a group {name} is in.")
        if own.level(bit) > limit.level(bit):
            out.append(f"The share itself stops at {['no access', 'Read', 'Change'][limit.level(bit)]}, and Windows applies the stricter of the two.")
        return out

    def _lost_rule(self, u: Unit, bit: int) -> list[str]:
        d, out = self.d, []
        if any(e.deny and e.files and d.members(e.who) & bit for e in u.folder.entries):
            out.append("SharePoint has no deny entry, so the one that stops this today is gone.")
        if ntfs(u.folder, d).level(bit) > share_limit(u.path, self.shared, d).level(bit):
            out.append("SharePoint has no second limit on the share, so only the folder's wider right is left.")
        if any(not e.files and not e.deny and e.mask and d.members(e.who) & bit for e in u.folder.entries):
            out.append("SharePoint has no right for the folder without its files, so the entry opens the files too.")
        if any(not e.deny and e.files and e.mask & WRITE and d.members(e.who) & bit for e in u.folder.entries) and not ntfs(u.folder, d).read & bit:
            out.append("SharePoint has no right to add files without opening them.")
        return out

    def notes(self) -> list[str]:
        d, out = self.d, []
        who = {e.who for f in self.folders for e in f.entries}
        by = lambda kind: sorted(w for w in who if d.kind(w) == kind)
        if x := by("no name"):
            out.append(f"{len(x)} entry owner has only a number ({x[0]}). It is left out. Confirm that the account was deleted." if len(x) == 1
                       else f"{len(x)} accounts have only a number, such as {x[0]}. They are left out. Confirm that they were deleted.")
        if d.off:
            out.append(f"Switched-off accounts are left out: {', '.join(list(d.off.values())[:5])}{' and others' if len(d.off) > 5 else ''}.")
        if d.unknown_members:
            out.append(f"Group members who are not in the people list are not checked: {', '.join(d.unknown_members[:5])}{' and others' if len(d.unknown_members) > 5 else ''}.")
        if any(e.who.lower() == "creator owner" for f in self.folders for e in f.entries):
            out.append("CREATOR OWNER gives a file's author extra rights. That cannot be checked from this output and is left out.")
        if by("server"):
            out.append("The server's own administrators and the system account are left out. Site owners take their place.")
        return out

    def blockers(self, mode: str, decisions: dict[str, str]) -> list[dict]:
        d, out = self.d, []
        more = [u for u in self.units if any(u.after.at_least(n) & ~u.target.at_least(n) for n in LEVELS)]
        less = [u for u in self.units if any(u.target.at_least(n) & ~u.after.at_least(n) for n in LEVELS)]
        for u, kind in [(u, "more") for u in more] + [(u, "less") for u in less]:
            hit = 0
            for n in LEVELS:
                a, t = u.after.at_least(n), u.target.at_least(n)
                hit |= a & ~t if kind == "more" else t & ~a
            opened = (u.after.read & ~u.target.read).bit_count() if kind == "more" else 0
            first = next(p for p in d.people if d.bit[p.login] & hit)
            out.append({"kind": kind, "folder": u.path, "people": hit.bit_count(), "opened": opened, "person": first.login,
                        "confidential": any(f.label.lower().endswith("confidential") for f in u.files)})
        out.sort(key=lambda b: (b["kind"] != "more", not b["confidential"], not b["opened"], b["folder"]))
        answered = {k.lower() for k, v in decisions.items() if v in ("limit", "keep")}
        for u in self.units:
            if u.wide and u.path.lower() not in answered:
                out.append({"kind": "decide", "folder": u.path, "people": u.today.read.bit_count(), "editors": u.today.at_least(2).bit_count(),
                            "files": [f.path.split("\\")[-1] for f in u.files if f.label.lower().endswith("confidential")]})
        strange = sorted({e.who for f in self.folders for e in f.entries if d.kind(e.who) == "unknown"})
        out += [{"kind": "unknown", "who": w, "folder": next(f.path for f in self.folders if any(e.who == w for e in f.entries))} for w in strange[:20]]
        inside: dict[str, dict] = {}
        for path, who in [(f.path, e.who) for f in self.folders for e in f.entries] + [(s[0], s[1]) for s in self.shared]:
            if "group" in d.kind(who):
                g = d.groups[short(who)]
                for s in g.strangers:
                    inside.setdefault(s, {"kind": "member", "folder": path, "who": s, "group": g.name})
        out += [inside[s] for s in sorted(inside)[:20]]
        if mode == "groups":
            out += [{"kind": "file", "folder": u.path} for u in self.units if u.folder.is_file and u.unique][:20]
        return out

    def report(self, mode: str, decisions: dict[str, str]) -> dict:
        d = self.d
        stops = self.blockers(mode, decisions)
        # A page cannot show thousands of columns. The people whose access changes come first.
        moved = 0
        for u in self.units:
            for n in LEVELS:
                moved |= (u.after.at_least(n) ^ u.target.at_least(n)) | (u.today.at_least(n) ^ u.target.at_least(n))
        opened = lost = 0
        for u in self.units:
            opened |= u.after.read & ~u.target.read
            lost |= u.target.read & ~u.after.read
        first = {b["person"] for b in stops if "person" in b}
        shown = d.people if len(d.people) <= SHOWN else sorted(d.people, key=lambda p: (p.login not in first, not d.bit[p.login] & moved))[:SHOWN]
        return {
            "mode": mode, "go": not stops, "opened": opened.bit_count(), "lost": lost.bit_count(), "blockers": stops, "notes": self.notes(), "listed": len(self.folders), "total": len(d.people),
            "people": [{"login": p.login, "name": p.name, "role": p.role} for p in shown],
            "folders": [{
                "path": u.path, "depth": sum(1 for v in self.units if v is not u and under(u.path, v.path)), "unique": u.unique, "wide": u.wide, "editors": u.today.at_least(2).bit_count(),
                "today": "".join(str(u.today.level(d.bit[p.login])) for p in shown),
                "target": "".join(str(u.target.level(d.bit[p.login])) for p in shown),
                "after": "".join(str(u.after.level(d.bit[p.login])) for p in shown),
                "labels": sorted({f.label for f in u.files if f.label}), "files": len(u.files),
                "grants": [{"who": g.who.split("\\")[-1], "level": LEVELS[g.level], "new": g.new,
                            "people": g.members.bit_count()} for g in u.grants] if u.unique else [],
            } for u in self.units],
        }

    def readable(self, login: str, state: str) -> list[File]:
        bit = self.d.bit[login]
        return [f for u in self.units if (u.today if state == "today" else u.after).read & bit for f in u.files]
