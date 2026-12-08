"""Ticket text. Code builds the facts and a template; a model may reword it, and the wording is kept only
if it names the site and root equipment and introduces no number or equipment id the facts do not contain."""

from __future__ import annotations

import re
from typing import Any

from . import llm
from .data import SITES


def clock(t: int) -> str:
    return f"{2 + t // 3600:02d}:{t % 3600 // 60:02d}:{t % 60:02d}"


def facts(inc: dict[str, Any]) -> dict[str, Any]:
    root = inc["root"]
    kids = [e for e in inc["events"] if e["equip"] != root["equip"] or e["type"] != root["type"]]
    return {"site": inc["site"], "site_name": SITES[inc["site"]]["name"], "equip": root["equip"],
            "label": root["label"], "at": clock(root["t"]), "priority": inc["priority"],
            "queue": inc["queue"], "sla_min": inc["sla_min"], "dependents": kids,
            "repeats": next((e["repeats"] for e in inc["events"] if e["equip"] == root["equip"]), 1)}  # fmt: skip


def _core(f: dict[str, Any]) -> str:
    body = f"{f['equip']}: {f['label']} at {f['site_name']} ({f['site']}), first seen {f['at']} UTC."
    if f["repeats"] > 1:
        body += f" Repeated {f['repeats']} times."
    if f["dependents"]:
        names = ", ".join(sorted({e["equip"] for e in f["dependents"]}))
        body += f" {len(f['dependents'])} dependent alarm(s) folded in: {names}."
    return body


def _route(f: dict[str, Any]) -> str:
    return f" Route: {f['queue']}. Acknowledge within {f['sla_min']} min."


def template(inc: dict[str, Any]) -> dict[str, str]:
    f = facts(inc)
    return {"title": f"[{f['site']}] {f['equip']}: {f['label']} (P{f['priority']})", "body": _core(f) + _route(f)}


def _allowed(inc: dict[str, Any]) -> tuple[set[str], set[str]]:
    f = facts(inc)
    nums = {str(f["priority"]), str(f["sla_min"]), str(f["repeats"]), str(len(f["dependents"]))}
    nums |= {n for s in (f["at"], f["site"], f["site_name"], *[e["equip"] for e in inc["events"]]) for n in re.findall(r"\d+", s)}
    nums |= {str(int(n)) for n in nums if n.isdigit()}
    equips = {e["equip"] for e in inc["events"]} | {inc["root"]["equip"]}
    return nums, equips


def validate(inc: dict[str, Any], text: str) -> str | None:
    """None if the text is acceptable, else the reason it was rejected."""
    f = facts(inc)
    low = text.lower()
    if f["equip"].lower() not in low:
        return f"does not name root equipment {f['equip']}"
    if f["site"] not in low and f["site_name"].lower() not in low:
        return f"does not name site {f['site']}"
    nums, equips = _allowed(inc)
    stray = [n for n in re.findall(r"\d+", text) if n not in nums and str(int(n)) not in nums]
    if stray:
        return f"introduces number {stray[0]} not in the facts"
    known = {e for s in SITES.values() for e in s["topo"]}
    for tok in re.findall(r"\b(?:ups|pdu|crac|rack|door|badge|sw|gw)-[\w]+", low):
        if tok in known and tok not in {e.lower() for e in equips}:
            return f"names {tok}, which is not part of this incident"
    return None


def draft(inc: dict[str, Any], use_llm: bool, visitor: str = "") -> dict[str, Any]:
    base = template(inc)
    out = {**base, "source": llm.source_label(None), "steps": inc["runbook"]}
    if not (use_llm and llm.enabled()):
        return out
    f = facts(inc)
    n = len(f["dependents"])
    reply = llm.chat(
        f'Write one sentence in this form: "{f["equip"]} at {f["site_name"]} ({f["site"]}) reported <alarm> at <time> UTC'
        + (', with <n> dependent alarms."' if n else '."')
        + " Use only the facts below.",
        f"alarm: {f['label']}. time: {f['at']}."
        + (f" n: {n} ({', '.join(sorted({e['equip'] for e in f['dependents']}))})." if n else ""),
        visitor,
        60,
    )
    if reply is None:
        return out
    why = validate(inc, reply.text)
    if why:
        return {**out, "source": llm.source_label(reply, used_fallback=True), "rejected": why}
    return {**out, "body": reply.text + _route(f), "source": llm.source_label(reply)}
