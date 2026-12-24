"""Repairs, tried on a copy of the exports the way the connector or the firm would really do them."""
import difflib
from dataclasses import dataclass, replace

from .access import View, inside
from .bundle import FILE_NAMES, Account, Bundle, Copy, dump

IMPLEMENTATION, FIRM_IT = "Implementation team", "Firm IT"
DMS_ADMIN, RISK = "Firm's DMS admin", "Firm's risk team"


def plural(n: int, word: str, many: str = "") -> str:
    return f"{n:,} {word if n == 1 else many or word + 's'}"


@dataclass(frozen=True)
class Cause:
    title: str
    why: str
    fix: str = ""
    owner: str = ""     # Only where no repair in FIXES names one.


CAUSES = {
    "nested_groups": Cause(
        "Group inside a group was not opened",
        "The library copied only the direct members of each group. People who belong through another group count as "
        "outsiders, so a screen does not stop them and a grant does not reach them.", "expand_groups"),
    "old_permissions": Cause(
        "Library still uses the old permissions",
        "Security or a wall changed in the DMS after the library took its copy.", "permission_sync"),
    "old_groups": Cause(
        "Library still uses the old group list",
        "Someone joined or left a group after the library took its copy.", "permission_sync"),
    "locked_out": Cause(
        "New wall also shut out the service user",
        "The connector can no longer read these documents, so it cannot learn about the wall. The old copy stays "
        "searchable, and another permission sync changes nothing.", "admit_service"),
    "no_service_access": Cause(
        "Service user cannot read the documents",
        "The DMS refuses the connector, so the documents never reach the library.", "admit_service"),
    "wrong_mapping": Cause(
        "Login is tied to someone else's DMS user",
        "The library acts for the wrong person, often because an address was given to a new joiner.", "rematch"),
    "disabled": Cause(
        "No active DMS user, but the library account works",
        "The DMS lets this person open nothing, and the library still answers them.", "suspend"),
    "unmapped": Cause(
        "Signs in, but is tied to no DMS user",
        "Single sign-on works. The SSO ID in the DMS does not match the login, so the library cannot tell who this is "
        "and shows nothing.", "fix_sso"),
    "not_assigned": Cause(
        "Not assigned to the app in the firm's directory",
        "Single sign-on refuses this person.", "provision"),
    "no_account": Cause("No library account", "The person was never provisioned.", "provision"),
    "suspended": Cause("Library account is suspended", "The person is refused after sign-on.", "provision"),
    "skipped": Cause(
        "Connector skipped documents after an error",
        "A page of the document list failed, and the connector went on to the next page without asking again.",
        "read_missing"),
    "not_indexed": Cause(
        "Not in the index, and the log does not say why",
        "The service user can read these documents, but the index has no row for them.", "read_missing"),
    "index_failed": Cause(
        "Text could not be read",
        "The document arrived but could not be indexed, for example because it has a password. No sync repairs this.",
        owner="Engineering, or the firm if the file has a password"),
    "index_pending": Cause("Still waiting to be indexed", "The document arrived and is in the queue.",
                           owner="Engineering"),
}

# id: (title, owner, what it does)
FIXES = {
    "expand_groups": ("Open groups inside groups", IMPLEMENTATION,
                      "Sets expand_nested_groups to true and copies every group again with all its members."),
    "permission_sync": ("Run a permission sync", IMPLEMENTATION,
                        "Copies groups, security and walls again for every document the service user can read."),
    "read_missing": ("Read the missing documents", IMPLEMENTATION,
                     "Asks the DMS again for every document that is not in the index."),
    "rematch": ("Match the wrong logins again", IMPLEMENTATION,
                "Ties each of these accounts to the DMS user whose SSO ID is the login."),
    "suspend": ("Suspend accounts without an active DMS user", IMPLEMENTATION, "They can no longer search."),
    "fix_sso": ("Correct the SSO IDs in the DMS", DMS_ADMIN,
                "Sets the SSO ID to the login the directory sends, then matches the accounts again."),
    "provision": ("Assign and provision the missing people", FIRM_IT,
                  "Assigns the app in the directory and opens the library account."),
    "admit_service": ("Let the service user into {ws}", RISK,
                      "Adds the service user to the wall or the security of this workspace, then syncs it."),
    "purge_orphans": ("Remove deleted documents from the index", IMPLEMENTATION,
                      "Drops index rows that have no document in the DMS."),
    "wall_interval": ("Sync permissions every {hours:g} hours", IMPLEMENTATION,
                      "Shortens the permission sync so that a new wall arrives within your limit."),
    "hold": ("Hold back {ws}", IMPLEMENTATION,
             "Takes the workspace out of the launch and deletes it from the index."),
}


def sync_hours(b: Bundle) -> tuple[float, float]:
    """(hours one full permission pass takes, longest time a new wall can wait)."""
    lib = b.connector["full_library"]
    requests = -(-lib["documents"] // lib["page_size"])
    one_pass = requests / lib["requests_per_minute"] / 60
    return one_pass, max(one_pass, b.connector["permission_sync_hours"])


def _copy_groups(b: Bundle) -> None:
    v = View(b)
    members: dict[str, set] = {}
    for who, groups in (v.groups if b.connector["expand_nested_groups"] else v.direct).items():
        for g in groups:
            members.setdefault(g, set()).add(who)
    b.library_groups = {g: frozenset(members[g]) for g in b.groups if g in members}


def _copy_documents(b: Bundle, docs: list[str], add: bool) -> None:
    v = View(b)
    now = b.connector["exported_at"]
    for d in docs:
        if not v.service_reads(d):
            continue  # The DMS refuses the read, and the connector keeps what it had.
        old = b.index.get(d)
        if old:
            b.index[d] = replace(old, sec=v.security(d), copied_at=now)
        elif add and v.in_scope(d):
            b.index[d] = Copy(d, "ready", v.security(d), now)
            b.log.append({"ts": now, "request_id": f"retry-{len(b.log) + 1}", "op": "list_documents",
                          "workspace": v.workspace[d], "from": d, "to": d, "status": 200})


def _admit(b: Bundle, ws: str) -> None:
    svc = ("u", b.connector["service_user"])
    v = View(b)
    if any(w.kind == "exclude" and inside(svc[1], v.groups[svc[1]], w.members) for w in v.walls.get(ws, [])):
        return  # A wall that names the service user is the firm's explicit decision.
    active = {w.id for w in v.walls.get(ws, [])}
    b.walls = [replace(w, members=(*w.members, svc))
               if w.id in active and w.kind == "only" and svc not in w.members else w for w in b.walls]
    v = View(b)
    for d in [d for d in v.documents if v.workspace[d] == ws]:
        if not v.service_reads(d):
            o = b.objects[d]
            while o.default == "inherit":
                o = b.objects[o.parent]
            entries = tuple(e for e in o.entries if e[:2] != svc)
            b.objects[o.id] = replace(o, entries=(*entries, (*svc, "read")))
            v = View(b)
    _copy_documents(b, [d for d in v.documents if v.workspace[d] == ws], add=True)


def wrong_logins(v: View) -> list[str]:
    return [p for p in v.people if v.active(p) for acts_for in [v.sign_in(p)[0]] if acts_for not in ("", p)]


def hidden_risks(v: View) -> list[tuple[str, str]]:
    """(what is wrong, repair) for faults that no document shows today but the next sync or matter can."""
    out = []
    shown = {f.person for f in v.findings() if f.kind == "breach" and "wrong_mapping" in f.causes}
    for p in wrong_logins(v):
        if p not in shown:
            out.append((f"the login of {p} acts for {v.sign_in(p)[0]}", "rematch"))
    if not v.b.connector["expand_nested_groups"]:
        nested = {g for g, ms in v.b.groups.items() if any(k == "g" for k, _ in ms)}
        for ws, walls in v.walls.items():
            for w in walls:
                hit = [n for k, n in w.members if k == "g" and n in nested]
                if hit and ws in v.b.connector["scope"]:
                    out.append((f"{w.id} relies on {hit[0]}, a group with groups inside, and the connector does not "
                                "open those", "expand_groups"))
    for (ws, *_), docs in v.alike.items():
        if not v.in_scope(docs[0]) or v.absent(docs[0]) in ("", "no_service_access"):
            continue
        hit = {p: causes for p in v.people if (causes := v.waiting_breach(p, docs[0]))}
        fixes = dict.fromkeys(CAUSES[c].fix for causes in hit.values() for c in causes)
        out += [(f"{plural(len(docs), 'document')} that {'is' if len(docs) == 1 else 'are'} not searchable yet would "
                 f"open to {plural(len(hit), 'person', 'people')} the DMS bars, in {ws}",
                 f"{fix}:{ws}" if fix == "admit_service" else fix) for fix in fixes]
    return out


def _accounts(b: Bundle, cause: str) -> list[str]:
    return list(dict.fromkeys(f.person for f in View(b).findings() if cause in f.causes))


def _match(b: Bundle, login: str) -> str:
    return next((u.id for u in b.users.values() if u.sso_id == login), "")


def apply(old: Bundle, fix: str, wall_hours: float = 4) -> Bundle:
    b = old.copy()
    kind, _, ws = fix.partition(":")
    if kind not in FIXES:
        raise ValueError(f"unknown fix {fix}")
    if kind in ("hold", "admit_service") and (ws not in b.objects or b.objects[ws].type != "workspace"):
        raise ValueError(f"no workspace {ws}")
    v = View(b)
    if kind == "expand_groups":
        b.connector["expand_nested_groups"] = True
        _copy_groups(b)
    elif kind == "permission_sync":
        _copy_groups(b)
        _copy_documents(b, v.documents, add=False)
    elif kind == "read_missing":
        _copy_documents(b, [d for d in v.documents if d not in b.index], add=True)
    elif kind == "rematch":
        for who in wrong_logins(v):
            login = b.directory[v.employee[who]].upn
            b.accounts[login] = replace(b.accounts[login], dms_user=_match(b, login))
    elif kind == "suspend":
        for who in _accounts(b, "disabled"):
            login = b.directory[v.employee[who]].upn
            b.accounts[login] = replace(b.accounts[login], active=False)
    elif kind == "fix_sso":
        for who in _accounts(b, "unmapped"):
            login = b.directory[v.employee[who]].upn
            b.users[who] = replace(b.users[who], sso_id=login)
            b.accounts[login] = replace(b.accounts[login], dms_user=who)
    elif kind == "provision":
        for who in {p for c in ("not_assigned", "no_account", "suspended") for p in _accounts(b, c)}:
            p = b.directory.get(v.employee[who])
            if p:
                b.directory[p.employee] = replace(p, assigned=True)
                had = b.accounts.get(p.upn)
                b.accounts[p.upn] = Account(p.upn, _match(b, p.upn) or (had.dms_user if had else ""), True)
    elif kind == "admit_service":
        _admit(b, ws)
    elif kind == "purge_orphans":
        for d in v.orphans:
            del b.index[d]
    elif kind == "wall_interval":
        b.connector["permission_sync_hours"] = wall_hours
    elif kind == "hold":
        b.connector["scope"] = [w for w in b.connector["scope"] if w != ws]
        b.connector["held_back"] = [*b.connector["held_back"], ws]
        b.index = {d: c for d, c in b.index.items() if v.workspace.get(d) != ws}
    return b


def wanted(b: Bundle, wall_hours: float) -> dict[str, Bundle]:
    """Repairs the present findings call for, each with its result, leaving out any that would change nothing."""
    v = View(b)
    out: dict[str, None] = {}
    for f in v.findings():
        for c in f.causes:
            fix = CAUSES[c].fix
            if fix:
                out[f"{fix}:{f.workspace}" if fix == "admit_service" else fix] = None
    out |= dict.fromkeys(fix for _, fix in hidden_risks(v))
    for w, hours, readable in v.late_walls():
        if hours > wall_hours:
            out["permission_sync" if readable else f"admit_service:{w.workspace}"] = None
    if v.orphans:
        out["purge_orphans"] = None
    one_pass, wait = sync_hours(b)
    if one_pass <= wall_hours < wait:
        out["wall_interval"] = None
    tried = {fix: apply(b, fix, wall_hours) for fix in out}
    return {fix: after for fix, after in tried.items() if after != b}


def score(b: Bundle) -> tuple[int, int]:
    return View(b).score()


def plan(b: Bundle, wall_hours: float) -> list[dict]:
    """Best next repair first, and never one that opens a new breach while another choice exists."""
    steps, now = [], b
    done: set[str] = set()
    first: dict[str, tuple] = {}
    while len(steps) < 15:
        tried = [(score(after), fix, after) for fix, after in wanted(now, wall_hours).items() if fix not in done]
        if not tried:
            break
        (breach, missing), fix, now = min(tried, key=lambda t: t[0])
        done.add(fix)
        first = first or {f: s for s, f, _ in tried}
        alone = first.get(fix)
        steps.append(describe(fix, wall_hours) | {
            "fix": fix, "breach": breach, "missing": missing,
            "now": {"breach": alone[0], "missing": alone[1]} if alone else None})
    return steps


def owners(causes: tuple) -> str:
    """Who has to act on these causes."""
    return " and ".join(dict.fromkeys(CAUSES[c].owner or FIXES[CAUSES[c].fix][1] for c in causes))


def describe(fix: str, wall_hours: float) -> dict:
    kind, _, ws = fix.partition(":")
    title, owner, does = FIXES[kind]
    return {"id": fix, "title": title.format(ws=ws, hours=wall_hours), "owner": owner, "does": does}


def changes(before: Bundle, after: Bundle, limit: int = 60) -> list[dict]:
    a, b = dump(before), dump(after)
    out = []
    for name in FILE_NAMES:
        lines = [x for x in difflib.unified_diff(a[name].splitlines(), b[name].splitlines(), lineterm="", n=0)
                 if not x.startswith(("---", "+++", "@@"))]
        if lines:
            out.append({"file": name, "lines": lines[:limit], "more": max(0, len(lines) - limit)})
    return out
