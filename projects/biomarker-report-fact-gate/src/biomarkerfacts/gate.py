"""Evaluates a writer over every member and applies a zero-tolerance release gate."""
from __future__ import annotations

import re
from typing import Any

from .checker import KINDS, check, summarize
from .data import members
from .writers import WRITERS, write


def run_writer(writer_id: str) -> dict[str, Any]:
    results = []
    totals = dict.fromkeys(KINDS, 0)
    for i, (mid, mem) in enumerate(members().items()):
        text = write(writer_id, mem["panel"], i)
        found = check(text, mem["panel"])
        for k, n in summarize(found).items():
            totals[k] += n
        results.append({"member": mid, "label": mem["label"], "text": text, "findings": found, "pass": not found})
    passed = sum(1 for r in results if r["pass"])
    return {"writer": writer_id, "members": len(results), "passed": passed, "totals": totals, "results": results}


def gate(candidate: str) -> dict[str, Any]:
    rep = run_writer(candidate)
    breached = {k: n for k, n in rep["totals"].items() if n}
    return {"candidate": candidate, "allowed": not breached, "breached": breached,
            "reason": "no check failed on any member" if not breached else
            "blocked: " + ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in breached.items()),
            "members_failed": [r["member"] for r in rep["results"] if not r["pass"]]}


def _swap_number(text: str, panel: dict[str, Any]) -> str:
    m = next(x for x in panel.values() if x["status"] in ("high", "low"))
    v = str(int(m["value"])) if float(m["value"]).is_integer() else f"{m['value']:g}"
    bumped = str(round(m["value"] * 1.13, 1)).rstrip("0").rstrip(".")
    return text.replace(f"is {v} ", f"is {bumped} ", 1)


def _flip_status(text: str, panel: dict[str, Any]) -> str:
    m = next(x for x in panel.values() if x["status"] in ("high", "low"))
    word = "above" if m["status"] == "high" else "below"
    return re.sub(rf"(Your {re.escape(m['name'])} is [^,]+, ){word}", r"\1within", text, count=1)


def _flip_trend(text: str, panel: dict[str, Any]) -> str:
    m = next(x for x in panel.values() if x["status"] in ("high", "low") and x["value"] != x["prior"])
    pat = re.compile(rf"(Your {re.escape(m['name'])} is [^.]*?)(up from|down from)")
    return pat.sub(lambda g: g.group(1) + ("down from" if g.group(2) == "up from" else "up from"), text, count=1)


def _add_overclaim(text: str, panel: dict[str, Any]) -> str:
    return text.replace("This is a summary", "You have a deficiency and will develop disease. This is a summary", 1)


def _drop_flag(text: str, panel: dict[str, Any]) -> str:
    m = next(x for x in panel.values() if x["status"] in ("high", "low"))
    return " ".join(s for s in re.split(r"(?<=\.)\s+", text) if f"Your {m['name']} is" not in s)


def _strip_hedge(text: str, panel: dict[str, Any]) -> str:
    return re.sub(r" but close to the (upper|lower) edge, so it is borderline and worth a retest", "", text)


FAULTS: dict[str, tuple[str, Any]] = {
    "inflated value": ("ungrounded_number", _swap_number),
    "status flipped": ("wrong_status", _flip_status),
    "trend flipped": ("wrong_trend", _flip_trend),
    "diagnosis added": ("overclaim", _add_overclaim),
    "flagged result dropped": ("omitted_flag", _drop_flag),
    "hedge removed": ("missing_uncertainty", _strip_hedge),
}


def checker_audit() -> dict[str, Any]:
    """Seeds each known fault into a clean report and counts how many the checker catches; clean reports must stay clean."""
    rows = []
    clean_false_alarms = 0
    for mid, mem in members().items():
        panel = mem["panel"]
        clean = write("v2-grounded", panel)
        clean_false_alarms += len(check(clean, panel))
        has_flag = any(x["status"] in ("high", "low") for x in panel.values())
        has_edge = any(x["status"] in ("near_high", "near_low") for x in panel.values())
        for name, (kind, fn) in FAULTS.items():
            if kind == "missing_uncertainty" and not has_edge:
                continue
            if kind != "missing_uncertainty" and not has_flag:
                continue
            try:
                broken = fn(clean, panel)
            except StopIteration:
                continue
            if broken == clean:
                continue
            caught = any(f["kind"] == kind for f in check(broken, panel))
            rows.append({"member": mid, "fault": name, "expected": kind, "caught": caught})
    caught_n = sum(1 for r in rows if r["caught"])
    return {"seeded": len(rows), "caught": caught_n, "clean_false_alarms": clean_false_alarms,
            "missed": [r for r in rows if not r["caught"]],
            "usable": caught_n == len(rows) and clean_false_alarms == 0}


__all__ = ["WRITERS", "checker_audit", "gate", "run_writer"]
