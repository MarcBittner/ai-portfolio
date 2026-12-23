"""Replays each feed, compares with the old engine field by field and writes the cutover note."""

import re
from pathlib import Path

from . import hl7
from .data import FEEDS, FIXES, HOSPITAL, INTENDED

IRIS_DIR = Path(__file__).resolve().parents[2] / "iris" / "Cutover"


def _by_position(segments):
    seen, out = {}, {}
    for s in segments:
        seen[s.name] = seen.get(s.name, 0) + 1
        out[(s.name, seen[s.name])] = s
    return out


def compare(old: str, new: str) -> list[dict]:
    """Differences as {field, old, new}; a segment missing on one side is one difference."""
    a, b = _by_position(hl7.parse(old)), _by_position(hl7.parse(new))
    out = []
    for key in [*a, *(k for k in b if k not in a)]:
        left, right = a.get(key), b.get(key)
        if left is None or right is None:
            out.append({"field": key[0], "old": left.text() if left else "", "new": right.text() if right else ""})
            continue
        for n in range(1, max(len(left.fields), len(right.fields))):
            if left.get(n) != right.get(n):
                out.append({"field": f"{key[0]}-{n}", "old": left.get(n), "new": right.get(n)})
    return out


def objectscript(fix: str) -> str:
    """The block of the .cls file that the fix switches on, so the screen shows the code that runs."""
    for path in sorted(IRIS_DIR.glob("*.cls")):
        match = re.search(rf"^([ \t]*)// fix: {fix}\n(.*?)^[ \t]*// end fix", path.read_text(), re.MULTILINE | re.DOTALL)
        if match:
            indent = match.group(1)
            body = "\n".join(line.removeprefix(indent) for line in match.group(2).rstrip().split("\n"))
            return f"// {path.name}\n{body}"
    return ""


def replay(fixes: set[str], accepted: dict[str, str], signed: set[str]) -> dict:
    feeds = []
    for feed in FEEDS:
        groups: dict[str, dict] = {}
        messages = []
        for message in feed["messages"]:
            new = hl7.transform(feed["transform"], message["source"], fixes)
            diffs = compare(message["old"], new)
            for d in diffs:
                group = groups.setdefault(d["field"], {"field": d["field"], "examples": [], "messages": []})
                if message["id"] not in group["messages"]:
                    group["messages"].append(message["id"])
                    group["examples"].append({"message": message["id"], "old": d["old"], "new": d["new"]})
            messages.append({"id": message["id"], "source": message["source"], "old": message["old"], "new": new,
                             "differs": [d["field"] for d in diffs]})
        differences = []
        for field, group in groups.items():
            key = f"{feed['id']}:{field}"
            fix = next((k for k, v in FIXES.items() if v["feed"] == feed["id"] and v["field"] == field), None)
            intended = INTENDED.get(field)
            item = {**group, "key": key, "fix": fix, "accepted": accepted.get(key, "").strip() if intended else ""}
            if fix:
                item |= {"title": FIXES[fix]["title"], "impact": FIXES[fix]["impact"], "code": objectscript(fix)}
            elif intended:
                item |= {"title": "Intended change", "impact": intended["impact"], "suggested": intended["reason"]}
            else:
                item |= {"title": "Unexplained difference", "impact": "Not yet reviewed."}
            differences.append(item)
        differences.sort(key=lambda d: (d["fix"] is None, d["field"]))
        unexplained = sum(not d["accepted"] for d in differences)
        status = "open" if unexplained else "signed" if feed["id"] in signed else "ready"
        applied = [k for k, v in FIXES.items() if v["feed"] == feed["id"] and k in fixes]
        feeds.append({"id": feed["id"], "name": feed["name"], "route": feed["route"], "transform": feed["transform"],
                      "status": status, "open": unexplained, "replayed": len(messages),
                      "matching": sum(all(accepted.get(f"{feed['id']}:{f}", "").strip() and f in INTENDED
                                          for f in m["differs"]) for m in messages),
                      "differences": differences, "messages": messages,
                      "applied": [{"id": k, "title": FIXES[k]["title"], "code": objectscript(k)} for k in applied]})
    go = all(f["status"] == "signed" for f in feeds)
    return {"hospital": HOSPITAL, "go": go, "feeds": feeds, "note": note(feeds, go)}


def note(feeds: list[dict], go: bool) -> str:
    lines = [f"Cutover note: {HOSPITAL}, old engine to HealthConnect",
             "Decision: " + ("GO" if go else "NO GO. Feeds not signed off are listed below."), ""]
    for f in feeds:
        state = {"signed": "signed off", "ready": "ready to sign", "open": f"{f['open']} open"}[f["status"]]
        lines.append(f"{f['name']} ({f['route']}): {state}. {f['matching']} of {f['replayed']} replayed messages match.")
        lines += [f"  Mapping rule: {a['title']}." for a in f["applied"]]
        for d in f["differences"]:
            if d["accepted"]:
                lines.append(f"  Accepted change {d['field']}: {d['accepted']}")
            else:
                lines.append(f"  OPEN {d['field']}: {d['impact']}")
        lines.append("")
    return "\n".join(lines).rstrip()
