"""Alarm storm -> incidents. Deterministic rules; the model never decides what is a root cause."""

from __future__ import annotations

from typing import Any

from .data import MAINTENANCE, NEVER_SUPPRESS, QUEUE, RUNBOOK, SLA_MIN, TYPES, ancestors, kind

FLAP_GAP = 120
CAUSAL_WINDOW = 600


def _merge_repeats(alarms: list[dict]) -> list[dict]:
    """Same equipment and type within FLAP_GAP seconds of the last repeat is one event."""
    events: list[dict] = []
    last: dict[tuple, dict] = {}
    for a in alarms:
        key = (a["site"], a["equip"], a["type"])
        ev = last.get(key)
        if ev and a["t"] - ev["last_t"] <= FLAP_GAP:
            ev["ids"].append(a["id"])
            ev["last_t"] = a["t"]
            continue
        ev = {"site": a["site"], "equip": a["equip"], "type": a["type"], "first_t": a["t"],
              "last_t": a["t"], "ids": [a["id"]]}  # fmt: skip
        events.append(ev)
        last[key] = ev
    return events


def _window_for(ev: dict, windows: list[dict]) -> dict | None:
    if ev["type"] in NEVER_SUPPRESS:
        return None
    chain = {ev["equip"], *ancestors(ev["site"], ev["equip"])}
    for w in windows:
        if w["site"] == ev["site"] and w["equip"] in chain and w["start"] <= ev["first_t"] <= w["end"]:
            return w
    return None


def _root_of(ev: dict, by_key: dict[tuple, list[dict]]) -> dict:
    """Topmost alarmed ancestor that fired within CAUSAL_WINDOW before this event, else itself."""
    root = ev
    for anc in ancestors(ev["site"], ev["equip"]):
        for cand in by_key.get((ev["site"], anc), []):
            if cand["first_t"] <= ev["first_t"] <= cand["first_t"] + CAUSAL_WINDOW:
                root = cand
                break
    return root


def _priority(root: dict, members: list[dict]) -> tuple[int, list[str]]:
    prio = TYPES[root["type"]]["prio"]
    why = [f"base P{prio} for {TYPES[root['type']]['label']}"]
    if any(m["type"] == "temp_high" for m in members if m is not root) and prio > 1:
        prio -= 1
        why.append("downstream rack temperature alarm: raised one level")
    if len(members) - 1 >= 5 and prio > 1:
        prio -= 1
        why.append(f"{len(members) - 1} dependent alarms: raised one level")
    return prio, why


def correlate(alarms: list[dict], windows: list[dict] | None = None) -> dict[str, Any]:
    windows = MAINTENANCE if windows is None else windows
    events = _merge_repeats(alarms)
    suppressed: list[dict] = []
    live: list[dict] = []
    for ev in events:
        w = _window_for(ev, windows)
        if w:
            ev["suppressed_by"] = w["ref"]
            suppressed.append(ev)
        else:
            live.append(ev)
    by_key: dict[tuple, list[dict]] = {}
    for ev in live:
        by_key.setdefault((ev["site"], ev["equip"]), []).append(ev)
    groups: dict[int, list[dict]] = {}
    roots: dict[int, dict] = {}
    for ev in live:
        r = _root_of(ev, by_key)
        groups.setdefault(id(r), []).append(ev)
        roots[id(r)] = r
    incidents = []
    for rid, members in groups.items():
        root = roots[rid]
        members.sort(key=lambda e: e["first_t"])
        if members[0] is not root:
            members.remove(root)
            members.insert(0, root)
        prio, why = _priority(root, members)
        k = kind(root["site"], root["equip"])
        incidents.append({
            "key": f"{root['site']}|{root['equip']}|{root['type']}",
            "site": root["site"], "root": {"equip": root["equip"], "type": root["type"],
                                           "label": TYPES[root["type"]]["label"], "t": root["first_t"]},
            "priority": prio, "priority_why": why, "queue": QUEUE[k], "sla_min": SLA_MIN[prio],
            "first_t": root["first_t"],
            "events": [{"equip": e["equip"], "type": e["type"], "t": e["first_t"], "repeats": len(e["ids"]),
                        "ids": e["ids"]} for e in members],
            "alarm_ids": [i for e in members for i in e["ids"]],
            "runbook": RUNBOOK.get(root["type"], []),
        })  # fmt: skip
    incidents.sort(key=lambda i: (i["priority"], i["first_t"], i["key"]))
    return {"incidents": incidents, "suppressed": [{"equip": e["equip"], "site": e["site"], "type": e["type"],
                                                     "t": e["first_t"], "ids": e["ids"], "window": e["suppressed_by"]}
                                                    for e in suppressed]}  # fmt: skip


def attribution(result: dict[str, Any]) -> dict[str, str]:
    """alarm_id -> incident key, or 'SUPPRESSED'."""
    out = {i: "SUPPRESSED" for s in result["suppressed"] for i in s["ids"]}
    for inc in result["incidents"]:
        for i in inc["alarm_ids"]:
            out[i] = inc["key"]
    return out
