"""Detection and policy. Plain code decides what is unusual and how bad it is; no model is involved here."""

from collections import defaultdict

from pram.seed import SERVICE_SCOPES, Event, build

STAFF, PATIENTS, LINKS, EVENTS = build()

BULK_WINDOW_MIN = 60
BULK_CHARTS = 15
SENSITIVE = {"germline test results", "tumor sequencing report"}

SIGNALS = {
    "no_relationship": (40, "no recorded case assignment for this patient record on that day"),
    "personal_link": (35, "the patient looks personally connected to the person reading"),
    "relationship_ended": (15, "their case assignment had already ended"),
    "bulk_export": (60, "far more patient records exported in an hour than this job needs"),
    "service_scope": (55, "a service account read data outside what it was built to use"),
    "sensitive": (15, "the section read is especially sensitive"),
}

CONTROLS = {
    "relationship": "Record opens need a case assignment or a written break-glass reason",
    "scopes": "Service tokens can only read the sections they declare",
    "bulk": f"Exports stop after {BULK_CHARTS} patient records an hour until a second person approves",
}


def _minutes(e: Event) -> int:
    return (e.day * 24 + e.hour) * 60 + e.minute


def active_link(e: Event):
    return next((x for x in LINKS if x.staff == e.staff and x.patient == e.patient and x.start <= e.day <= x.end), None)


def past_link(e: Event):
    return next((x for x in LINKS if x.staff == e.staff and x.patient == e.patient and x.end < e.day), None)


def _recent_exports(e: Event, events: list[Event]) -> int:
    t = _minutes(e)
    return len({x.patient for x in events
                if x.staff == e.staff and x.action == "export" and 0 <= t - _minutes(x) < BULK_WINDOW_MIN})


def signals(e: Event, events: list[Event]) -> dict[str, str]:
    s, p = STAFF[e.staff], PATIENTS[e.patient]
    found: dict[str, str] = {}
    if s.role == "service account" and e.section not in SERVICE_SCOPES[s.id]:
        found["service_scope"] = f"{s.name} is declared for {', '.join(sorted(SERVICE_SCOPES[s.id]))} and read {e.section}"
    if e.action == "export":
        n = max(_recent_exports(x, events) for x in events
                if x.staff == e.staff and x.action == "export" and x.day == e.day)
        if n > BULK_CHARTS:
            found["bulk_export"] = f"{n} different patient records exported within an hour on day {e.day}"
    if active_link(e) is None and not e.reason.startswith("break-glass:"):
        old = past_link(e)
        if old:
            found["relationship_ended"] = f"{old.kind} ({old.id}) ended on day {old.end}"
        found["no_relationship"] = "no assigned case, on-call page, pickup or claim covers this record on that day"
        if p.staff_id and p.staff_id != s.id:
            found["personal_link"] = f"the patient is a coworker ({STAFF[p.staff_id].role})"
        elif s.surname and p.surname == s.surname and p.zip == s.zip:
            found["personal_link"] = f"same surname ({p.surname}) and same ZIP code as the staff member"
        if e.section in SENSITIVE:
            found["sensitive"] = f"section read: {e.section}"
    return found


def alerts() -> list[dict]:
    """Events with signals, grouped into one case per incident so a reviewer reads cases, not rows."""
    groups: dict[tuple, list] = defaultdict(list)
    for e in EVENTS:
        found = signals(e, EVENTS)
        if not found:
            continue
        key = (e.staff, "bulk") if "bulk_export" in found else (
            (e.staff, "scope") if "service_scope" in found else (e.staff, e.patient))
        groups[key].append((e, found))
    out = []
    for rows in groups.values():
        merged: dict[str, str] = {}
        for _, found in rows:
            merged.update(found)
        first = rows[0][0]
        s = STAFF[first.staff]
        charts = sorted({e.patient for e, _ in rows})
        score = min(100, sum(SIGNALS[k][0] for k in merged))
        who = PATIENTS[charts[0]].name if len(charts) == 1 else f"{len(charts)} patients"
        out.append({
            "staff": s.id, "staff_name": s.name, "role": s.role, "patients": charts, "who": who, "score": score,
            "severity": "critical" if score >= 75 else "high" if score >= 55 else "review",
            "title": _title(s, merged, who),
            "signals": [{"key": k, "weight": SIGNALS[k][0], "meaning": SIGNALS[k][1], "evidence": v}
                        for k, v in sorted(merged.items(), key=lambda kv: -SIGNALS[kv[0]][0])],
            "events": [{"id": e.id, "day": e.day, "time": f"{e.hour:02d}:{e.minute:02d}", "patient": e.patient,
                        "action": e.action, "section": e.section} for e, _ in rows],
            "fix": _fix(merged),
        })
    out.sort(key=lambda a: (-a["score"], -len(a["events"]), a["staff"]))
    for i, a in enumerate(out, 1):
        a["id"] = f"A{i}"
    return out


def _title(s, found: dict, who: str) -> str:
    if "bulk_export" in found:
        return f"{s.name} ({s.role}) bulk-exported {who}' records"
    if "service_scope" in found:
        return f"{s.name} read lab results it was never meant to see"
    if "relationship_ended" in found:
        return f"{s.name} ({s.role}) still reads {who} after the case was reassigned"
    return f"{s.name} ({s.role}) opened {who}'s record with no case assignment"


def _fix(found: dict) -> str:
    if "bulk_export" in found:
        return "bulk"
    if "service_scope" in found:
        return "scopes"
    return "relationship"


def cleared() -> list[dict]:
    """Accesses that a simple after-hours or off-panel rule would flag, with the record that explains each."""
    out = []
    for e in EVENTS:
        if signals(e, EVENTS):
            continue
        link = active_link(e)
        if e.reason.startswith("break-glass:"):
            why = e.reason
        elif link and link.kind not in ("assigned case", "open claim", "scheduled specimen pickup"):
            why = f"{link.kind} ({link.id})"
        else:
            continue
        out.append({"event": e.id, "day": e.day, "time": f"{e.hour:02d}:{e.minute:02d}",
                    "staff_name": STAFF[e.staff].name, "who": PATIENTS[e.patient].name, "why": why})
    return out


def replay(enabled: set[str]) -> dict:
    """Run the same log through the controls: which accesses would have been refused."""
    blocked: set[str] = set()
    exported: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for e in EVENTS:
        s = STAFF[e.staff]
        if "scopes" in enabled and s.role == "service account" and e.section not in SERVICE_SCOPES[s.id]:
            blocked.add(e.id)
        if "relationship" in enabled and active_link(e) is None and not e.reason.startswith("break-glass:"):
            blocked.add(e.id)
        if "bulk" in enabled and e.action == "export":
            t = _minutes(e)
            recent = {p for m, p in exported[e.staff] if t - m < BULK_WINDOW_MIN}
            if e.patient not in recent and len(recent) >= BULK_CHARTS:
                blocked.add(e.id)
            else:
                exported[e.staff].append((t, e.patient))
    cases = alerts()
    rows = [{"id": a["id"], "title": a["title"], "events": len(a["events"]),
             "blocked": sum(x["id"] in blocked for x in a["events"])} for a in cases]
    flagged = {x["id"] for a in cases for x in a["events"]}
    return {"cases": rows, "blocked": len(blocked), "legit_blocked": len(blocked - flagged),
            "total": len(EVENTS), "controls": sorted(enabled)}


def summary() -> dict:
    a = alerts()
    return {"events": len(EVENTS), "staff": len(STAFF), "patients": len(PATIENTS),
            "flagged_events": sum(len(x["events"]) for x in a), "cases": len(a)}
