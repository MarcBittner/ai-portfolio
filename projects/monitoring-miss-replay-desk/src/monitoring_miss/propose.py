"""Model proposes one alarm; code parses, replays and grades it. The model never decides acceptance."""

from __future__ import annotations

import re
from typing import Any

from . import engine, llm
from . import scenarios as sc

SYSTEM = ("You are a platform engineer adding one alarm. Reply with exactly one line and nothing else: "
          "metric=<name> factor=<number> for=<minutes>. Pick the metric that moved first. The alarm threshold will be "
          "factor times that metric's quiet-day max, so use a factor of about 1.3 and for=3.")
_LINE = re.compile(r"metric\s*=\s*([a-z0-9_]+)\D+?factor\s*=\s*([0-9]*\.?[0-9]+)(?:\D+?for\s*=\s*(\d+))?", re.I)


def parse(scn: dict[str, Any], text: str) -> dict[str, Any] | None:
    m = _LINE.search(text)
    if not m or m.group(1) not in sc.SIGNALS:
        return None
    factor, for_min = float(m.group(2)), int(m.group(3) or 3)
    if not (0 < factor <= 20 and 1 <= for_min <= 30):
        return None
    thr = engine._round(max(scn["quiet"][m.group(1)]) * factor)
    return {"id": f"proposed-{m.group(1)}", "metric": m.group(1), "threshold": thr, "for_min": for_min, "factor": factor}


def prompt(scn: dict[str, Any], a: dict[str, Any]) -> str:
    lines = [f"Incident: {scn['title']}. Metrics that moved before or during impact, earliest first:"]
    for i in a["signals"]:
        lines.append(f"- {i['metric']}: first moved minute {i['onset']}, quiet-day max {max(scn['quiet'][i['metric']])}, "
                     f"incident peak {i['peak']}, alarm {'none' if i['status'] == 'blind' else i['status']}")
    return "\n".join(lines)


def propose(scn: dict[str, Any], use_llm: bool, visitor: str = "") -> dict[str, Any]:
    a = engine.analyze(scn)
    gap = a["earliest_gap"]
    code_rule = engine.synthesize(scn, gap) if gap else None
    out: dict[str, Any] = {"model_text": None, "model_rule": None, "model_grade": None,
                           "code_grade": engine.grade(scn, code_rule) if code_rule else None, "used": "code", "source": llm.source_label(None)}
    if not use_llm or not llm.enabled() or code_rule is None:
        return out
    try:
        reply = llm.chat(SYSTEM, prompt(scn, a), visitor, 40)
    except llm.LimitReached:
        out["source"] = "offline rules (free model limit reached)"
        return out
    if reply is None:
        return out
    out["model_text"] = reply.text
    rule = parse(scn, reply.text)
    out["source"] = llm.source_label(reply)
    if rule is None:
        out["source"] += "; its reply could not be parsed, code rule used"
        return out
    out["model_rule"] = rule
    out["model_grade"] = engine.grade(scn, rule)
    if out["model_grade"]["accepted"]:
        out["used"] = "model"
    else:
        out["source"] += "; its rule was rejected by the replay, code rule used"
    return out
