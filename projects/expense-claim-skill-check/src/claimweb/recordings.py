"""The recorded runs of Claude, as saved by tools/run_claude.py."""

import json

from .instructions import ROOT, skill_dir

RUNS = ROOT / "runs"


def words_in(way, name):
    text = (skill_dir(way) / name).read_text()
    if name == "SKILL.md":
        text = text.split("---\n", 2)[2]
    return len(text.split())


def all_runs(way, cid):
    return [json.loads(p.read_text()) for p in sorted((RUNS / way).glob(f"{cid}-*.json"))]


def first(way, cid):
    runs = all_runs(way, cid)
    return runs[0] if runs else None


def decision(run):
    """The lines of the last submit_decision the server accepted, or None."""
    if not run or run.get("broke_off"):
        return None
    for call in reversed(run["tool_calls"]):
        if call["tool"] == "submit_decision" and not call["error"]:
            return call["input"]["lines"]
    return None
