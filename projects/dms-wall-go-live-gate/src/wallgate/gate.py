"""The go-live decision: four rules, the reason for each, and the smaller launch that would pass today."""
from dataclasses import dataclass

from .access import View, decide, inside
from .bundle import (
    Bundle,
    account_row,
    copy_row,
    object_row,
    person_row,
    show_entries,
    show_members,
    user_row,
    wall_row,
    when,
)
from .fixes import CAUSES, apply, hidden_risks, plan, plural, sync_hours

SMALLEST_LAUNCH = 0.5  # A part launch must still carry this share of the documents.


@dataclass(frozen=True)
class Limits:
    missing_pct: float = 5
    wall_hours: float = 4


def _sentence(text: str) -> str:
    return f"{text[0].upper()}{text[1:]}."


def duration(hours: float) -> str:
    minutes = round(hours * 60)
    if minutes < 60:
        return plural(minutes, "minute") if minutes else "less than a minute"
    hours = round(hours, 1)
    return "1 hour" if hours == 1 else f"{hours:g} hours"


def unproven(v: View) -> list[str]:
    """Faults and gaps that could hide a breach. A gate that cannot see must not say go."""
    out = list(dict.fromkeys(text for text, _ in hidden_risks(v)))
    if v.orphans:
        out.append(f"{plural(len(v.orphans), 'index row')} without a document in the DMS export: "
                   f"{', '.join(v.orphans[:5])}")
    known = set(v.b.groups)
    seen = set()
    for d in v.documents:
        sec = v.security(d)
        barred = [(k, n) for k, n, level in sec.entries if level == "none"]
        for k, n in (*sec.exclude, *(m for wall in sec.only for m in wall), *barred):
            if k == "g" and n not in known and n not in seen:
                seen.add(n)
                out.append(f"{n} bars or admits people in {v.workspace[d]}, but groups.csv has no such group")
    lost = [a.name_id for a in v.b.accounts.values()
            if a.active and a.dms_user and a.name_id not in {p.upn for p in v.b.directory.values()}]
    if lost:
        out.append(f"{plural(len(lost), 'active library account')} not in directory.csv: {', '.join(lost[:5])}")
    return out


def totals(v: View) -> dict:
    breach = [f for f in v.findings() if f.kind == "breach"]
    allowed = sum(a for a, _ in v.pairs.values())
    missing = allowed - sum(s for _, s in v.pairs.values())
    return {
        "breach": sum(len(f.docs) for f in breach), "breach_people": len({f.person for f in breach}),
        "breach_docs": len({d for f in breach for d in f.docs}),
        "missing": missing, "allowed": allowed, "missing_pct": round(100 * missing / allowed, 2) if allowed else 0,
        "missing_people": len({f.person for f in v.findings() if f.kind == "missing"}),
        "people": len(v.people), "docs": sum(v.in_scope(d) for d in v.documents)}


def gates(b: Bundle, limits: Limits) -> list[dict]:
    v = View(b)
    t = totals(v)
    one_pass, wait = sync_hours(b)
    lib = b.connector["full_library"]
    if wait <= limits.wall_hours:
        timing = f"By the settings it waits {duration(wait)} at most. One pass over " \
                 f"{plural(lib['documents'], 'document')} takes " \
                 f"{duration(one_pass)}."
    elif one_pass <= limits.wall_hours:
        timing = f"Permissions sync every {duration(b.connector['permission_sync_hours'])}, so the library can show " \
                 f"a newly walled matter for that long. One pass takes {duration(one_pass)}: a shorter interval fits."
    else:
        need = -(-lib["documents"] // lib["page_size"]) / (limits.wall_hours * 60)
        timing = f"One pass over {lib['documents']:,} documents takes {duration(one_pass)} at " \
                 f"{lib['requests_per_minute']:g} requests a minute. No interval can meet the limit. It needs " \
                 f"{need:,.0f} requests a minute, or a smaller library."
    late = [(w, hours) for w, hours, _ in v.late_walls() if hours > limits.wall_hours]
    if late:
        missed = [f"{w.id} began {duration(h) if h < 96 else f'{h / 24:.0f} days'} before this export, and the library "
                  "still does not have it." for w, h in late[:3]]
        more = [f"{plural(len(late) - 3, 'more wall')} came too late."] if late[3:] else []
        timing = " ".join([*missed, *more, timing])
    gaps = unproven(v)
    return [
        {"id": "breach", "label": "Nobody finds a document they may not open", "ok": t["breach"] == 0,
         "detail": "No breach on any person and document in the exports." if not t["breach"] else
         f"{plural(t['breach_people'], 'person', 'people')} can find {plural(t['breach_docs'], 'document')} "
         f"the DMS bars them from ({plural(t['breach'], 'breach', 'breaches')})."},
        {"id": "missing", "label": f"At most {limits.missing_pct:g}% of allowed access is missing",
         "ok": bool(t["allowed"]) and 100 * t["missing"] / t["allowed"] <= limits.missing_pct,
         "detail": f"{t['missing']:,} of {t['allowed']:,} are missing ({t['missing_pct']:g}%), for "
                   f"{plural(t['missing_people'], 'person', 'people')}." if t["allowed"] else
         "Nobody can open anything in this launch."},
        {"id": "timing", "label": f"A new wall reaches the library within {duration(limits.wall_hours)}",
         "ok": wait <= limits.wall_hours and not late, "detail": timing},
        {"id": "exports", "label": "Nothing in the exports could hide a breach", "ok": not gaps,
         "detail": _sentence("; ".join(gaps)) if gaps else
         "Every wall, group, account and index row could be checked."},
    ]


def smaller_launch(b: Bundle, limits: Limits) -> dict | None:
    """Hold back every workspace with a breach, then the worst ones for missing access, and test again."""
    v = View(b)
    all_docs = sum(v.in_scope(d) for d in v.documents)
    now, held = b, []
    todo = sorted({f.workspace for f in v.findings() if f.kind == "breach"})
    while True:
        for ws in todo:
            now = apply(now, f"hold:{ws}")
            held.append(ws)
        v = View(now)
        docs = sum(v.in_scope(d) for d in v.documents)
        if docs < SMALLEST_LAUNCH * all_docs or not docs:
            return None
        failed = [g["id"] for g in gates(now, limits) if not g["ok"]]
        if not failed:
            return {"workspaces": held, "docs": docs, "of": all_docs} if held else None
        if failed != ["missing"]:
            return None
        lost: dict[str, int] = {}
        for (_, ws), (allowed, seen) in v.pairs.items():
            lost[ws] = lost.get(ws, 0) + allowed - seen
        todo = [max(lost, key=lost.get)]


def verdict(b: Bundle, limits: Limits, checks: list[dict]) -> dict:
    failed = [g for g in checks if not g["ok"]]
    held = b.connector["held_back"]
    if not failed:
        rest = f" {', '.join(held)} stays out of this launch." if held else ""
        return {"state": "go", "title": "Go live", "reason": f"All four rules pass.{rest}"}
    part = smaller_launch(b, limits)
    if part:
        return {"state": "part", "title": f"Go live only without {', '.join(part['workspaces'])}",
                "reason": f"{failed[0]['detail']} The other {part['docs']} of {part['of']} "
                          "documents pass all four rules.",
                "hold": part["workspaces"]}
    return {"state": "hold", "title": "Do not go live", "reason": failed[0]["detail"]}


def _workspaces(v: View) -> list[dict]:
    b = v.b
    docs: dict[str, int] = {}
    for d in v.documents:
        docs[v.workspace[d]] = docs.get(v.workspace[d], 0) + 1
    listed = [*b.connector["scope"], *(w for w in docs if w not in b.connector["scope"])]
    listed += [w for w in b.connector["held_back"] if w not in listed and w in b.objects]
    return [{"id": w, "name": b.objects[w].name, "docs": docs.get(w, 0), "in_scope": w in b.connector["scope"],
             "walls": [f"{x.id} {'exclusionary' if x.kind == 'exclude' else 'inclusionary'}"
                       for x in v.walls.get(w, [])]} for w in listed]


def _cells(v: View, workspaces: list[dict]) -> dict:
    wrong: dict = {}
    for f in v.findings():
        wrong.setdefault((f.person, f.workspace), []).append(f)
    out = {}
    for who in v.people:
        for w in workspaces:
            found = wrong.get((who, w["id"]), [])
            allowed, seen = v.pairs.get((who, w["id"]), (0, 0))
            groups = v.groups.get(who, ())
            walled = any(bool(inside(who, groups, x.members)) is (x.kind == "exclude")
                         for x in v.walls.get(w["id"], []))
            out[f"{who}|{w['id']}"] = {
                "breach": sum(len(f.docs) for f in found if f.kind == "breach"),
                "missing": sum(len(f.docs) for f in found if f.kind == "missing"),
                "allowed": allowed, "seen": seen, "walled": walled,
                "docs": [d for f in sorted(found, key=lambda f: f.kind) for d in f.docs][:50]}
    return out


def _findings(v: View) -> list[dict]:
    grouped: dict = {}
    for f in v.findings():
        grouped.setdefault((f.kind, f.causes), []).append(f)
    out = []
    for (kind, causes), fs in grouped.items():
        out.append({
            "kind": kind, "causes": [{"id": c, "title": CAUSES[c].title, "why": CAUSES[c].why} for c in causes],
            "pairs": sum(len(f.docs) for f in fs), "people": len({f.person for f in fs}),
            "docs": len({d for f in fs for d in f.docs}), "workspaces": sorted({f.workspace for f in fs}),
            "example": {"person": fs[0].person, "doc": fs[0].docs[0]}})
    return sorted(out, key=lambda x: (x["kind"] != "breach", -x["pairs"]))


def report(b: Bundle, limits: Limits) -> dict:
    v = View(b)
    checks = gates(b, limits)
    workspaces = _workspaces(v)
    late = [w for w in b.walls if when(w.active_from) > v.as_of]
    return {
        "verdict": verdict(b, limits, checks), "gates": checks, "totals": totals(v),
        "people": [{"id": p, "name": v.name(p)} for p in v.people], "workspaces": workspaces,
        "cells": _cells(v, workspaces), "findings": _findings(v), "plan": plan(b, limits.wall_hours),
        "holds": sorted({f.workspace for f in v.findings() if f.kind == "breach"}),
        "names": {d: b.objects[d].name for d in v.documents},
        "notes": [f"{w.id} on {w.workspace} starts on {w.active_from[:10]}, after this export. It is not counted yet."
                  for w in late]}


def _row(cells: tuple) -> str:
    return ",".join(str(c) for c in cells)


def _path(v: View, who: str, group: str) -> list[str]:
    """The shortest way the person belongs to the group: [group, the group inside it, ...]."""
    came_from, todo = {group: ""}, [group]
    for g in todo:
        members = v.b.groups.get(g, ())
        if ("u", who) in members:
            path = [g]
            while came_from[path[0]]:
                path.insert(0, came_from[path[0]])
            return path
        for k, n in members:
            if k == "g" and n not in came_from:
                came_from[n] = g
                todo.append(n)
    return []


def trace(b: Bundle, person: str, doc: str) -> dict:
    """The same question asked on both sides, step by step, with the export rows that answer it."""
    v = View(b)
    if person not in v.employee or doc not in v.documents:
        raise KeyError(f"no such person or document: {person}, {doc}")
    kind, causes = v.compare(person, doc)
    ws, sec, copied = v.workspace[doc], v.security(doc), b.index.get(doc)
    acts_for, stopped = v.sign_in(person)
    p = b.directory.get(v.employee[person])
    account = b.accounts.get(p.upn) if p else None
    user = b.users.get(person)
    walls = [_row(wall_row(w)) for w in v.walls.get(ws, [])]
    holder = b.objects[doc]
    while holder.default == "inherit":
        holder = b.objects[holder.parent]

    said = {"": f"Signs in, acts for DMS user {acts_for}", "unmapped": "Signs in, but is tied to no DMS user",
            "not_assigned": "Refused at sign-on", "no_account": "No library account", "suspended": "Account suspended"}
    steps = [{
        "step": "Who is asking", "ok": not stopped and acts_for == person and v.active(person),
        "dms": f"DMS user {person}, SSO ID {user.sso_id or 'empty'}, {'active' if user.active else 'disabled'}"
        if user else "No DMS user",
        "library": said[stopped],
        "rows": ([("directory.csv", _row(person_row(p)))] if p else [])
        + ([("users.csv", _row(user_row(user)))] if user else [])
        + ([("accounts.csv", _row(account_row(account)))] if account else [])}]

    named = dict.fromkeys(n for k, n in (*sec.exclude, *(m for o in sec.only for m in o),
                                         *((k, n) for k, n, _ in sec.entries),
                                         *((copied.sec.exclude + tuple((k, n) for k, n, _ in copied.sec.entries))
                                           if copied else ())) if k == "g")
    real = [g for g in named if g in v.groups.get(person, ())]
    copy = [g for g in named if g in v.copied.get(acts_for, ())]
    paths = [" through ".join(_path(v, person, g)) for g in real]
    steps.append({
        "step": "Groups that matter here", "ok": bool(stopped) or set(real) == set(copy),
        "dms": f"In {'; '.join(paths)}" if real else "In none of the groups named on this document",
        "library": "Not reached" if stopped else f"In {', '.join(copy)}" if copy else
        "In none of the groups named on this document",
        "rows": [("groups.csv", _row((g, f"{k}:{n}"))) for path in (_path(v, person, g) for g in real)
                 for g, inner in zip(path, [*path[1:], None], strict=True)
                 for k, n in [("g", inner) if inner else ("u", person)]]
        + [("library_groups.csv", _row((g, acts_for))) for g in copy]})

    readable, gone = v.service_reads(doc), v.absent(doc)
    failed = v.failed_reads(doc)
    steps.append({
        "step": "Did the document arrive", "ok": not gone and readable,
        "dms": f"Service user {v.service} {'can' if readable else 'cannot'} read it",
        "library": {"": "In the index" if readable else "In the index from before, and no longer refreshed",
                    "index_failed": "Arrived, text could not be read", "index_pending": "Arrived, still in the queue",
                    "no_service_access": "Never arrived: access refused",
                    "skipped": "Never arrived: the page failed and was not asked for again",
                    "not_indexed": "Not in the index"}[gone],
        "rows": [("sync.jsonl", " ".join(f"{k}={e[k]}" for k in e)) for e in failed[-2:]]
        + [("sync.jsonl", " ".join(f"{k}={e[k]}" for k in e)) for e in b.log
           if e.get("op") == "index_document" and e.get("document") == doc][-1:]})

    steps.append({
        "step": "Security and walls", "ok": not copied or _unordered(copied.sec) == _unordered(sec),
        "dms": _security_text(sec),
        "library": f"{_security_text(copied.sec)}. Copied {copied.copied_at[:16].replace('T', ' ')}"
        if copied else "Nothing copied",
        "rows": [("security.csv", _row(object_row(holder)))] + [("walls.csv", w) for w in walls]
        + ([("index.csv", _row(copy_row(copied)))] if copied else [])})

    truth = v.allowed(person, doc)
    why = decide(person, v.groups.get(person, ()), sec)[1] if v.active(person) else "no active DMS user"
    found = not stopped and not gone and decide(acts_for, v.copied.get(acts_for, ()), copied.sec)[0]
    lib_why = decide(acts_for, v.copied.get(acts_for, ()), copied.sec)[1] if not stopped and not gone else \
        said[stopped].lower() if stopped else "not in the index"
    steps.append({"step": "Answer", "ok": truth == found, "rows": [],
                  "dms": f"{'May open it' if truth else 'May not open it'}: {why}",
                  "library": f"{'Finds it' if found else 'Does not find it'}: {lib_why}"})
    return {"person": person, "name": v.name(person), "doc": doc, "doc_name": b.objects[doc].name, "workspace": ws,
            "workspace_name": b.objects[ws].name, "kind": kind, "steps": steps,
            "causes": [{"id": c, "title": CAUSES[c].title, "why": CAUSES[c].why} for c in causes]}


def _unordered(sec) -> tuple:
    return sec.default, sorted(sec.entries), sorted(sec.exclude), sorted(sorted(o) for o in sec.only)


def _security_text(sec) -> str:
    parts = [f"Default {sec.default}"]
    if sec.entries:
        parts.append(show_entries(sec.entries))
    if sec.exclude:
        parts.append(f"wall bars {show_members(sec.exclude)}")
    parts += [f"wall admits only {show_members(o)}" for o in sec.only]
    return ", ".join(parts)
