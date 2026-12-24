"""The signed decision, in words a leadership meeting can use and an engineer can act on."""

from datetime import date

from .estate import Estate
from .planner import advise
from .register import Register


class Refused(ValueError):
    pass


def long_date(d: date) -> str:
    return f"{d:%A} {d.day} {d:%B %Y}"


def one_line(text: str) -> str:
    return " ".join(text.split())


def sign(estate: Estate, reg: Register) -> dict:
    result = advise(estate, reg)
    if estate.kind != "state":
        raise Refused("A plan shows what the team intends. Sign on a state export, which shows what was built.")
    rows = result["workloads"]
    forced = [w for w in rows if w["call"] == "must" and w["now"] == "hold"]
    if forced:
        first = forced[0]
        raise Refused(f"{first['name']} is marked as must go, but it is blocked: {first['reasons'][0]['text']}. Fix it, or take the mark off.")
    if result["truncated"]:
        raise Refused("There are more paths than this check can list, so it cannot clear the wave. Export fewer workloads at a time.")
    go = [w for w in rows if w["now"] == "go"]
    hold = [w for w in rows if w["now"] == "hold"]
    lines = [f"# {one_line(reg.wave)}: cutover decision for {long_date(reg.cutover)}", ""]
    lines += [f"Checked on {long_date(reg.as_of)} against a Terraform state of {result['resources']} resources.", "", "## Decision", ""]
    lines.append(f"**Go ({len(go)}):** {', '.join(w['name'] for w in go) or 'none'}")
    lines += ["", f"**Hold ({len(hold)}):** {', '.join(w['name'] for w in hold) or 'none'}", ""]
    if hold:
        weekly = sum(w["weekly_cost"] for w in hold)
        lines += [f"Holding these keeps the old side running at ${weekly:,.0f} a week. The next wave is {long_date(reg.next_wave)}.", "", "## Why they wait", ""]
        for w in hold:
            lines.append(f"- **{w['name']}**: " + "; ".join(one_line(r["text"]) for r in w["reasons"]))
    if result["exposed"]:
        lines += ["", f"**Act now:** {', '.join(result['exposed'])} opens a path that is live today. Holding a cutover does not close it."]
    used = [e for e in reg.exceptions if not e.withdrawn and any(f["exception"] == e.id and not f["open"] for w in go for f in w["findings"])]
    lines += ["", "## Risk we carry", ""]
    lines += [f"- {e.id}, accepted by {one_line(e.owner) or 'nobody named'}, ends {long_date(e.expires)}: {one_line(e.reason)}" for e in used] or ["- No exceptions on the workloads that go."]
    going = {w["name"] for w in go}
    lines += [f"- {w['flaw']} in {w['package']} on {w['workload']} (CVSS {w['cvss']}), fix due {long_date(w['due'])}" for w in result["watch"] if w["workload"] in going]
    lines += [f"- No scan on file for the image of {name}" for name in result["unscanned"] if name in going]
    if result["agreed"]:
        lines += ["", "## Agreed work, checked in the export", ""]
        lines += [f"- {one_line(c['text'])}: {c['state']}" for c in result["agreed"]]
    if result["not_read"] or result["custom_roles"]:
        lines += ["", "## Not covered", ""]
    if result["custom_roles"]:
        lines.append(f"- Custom roles, whose permissions are not in the export: {', '.join(result['custom_roles'])}.")
    if result["not_read"]:
        lines += [f"- These resource types are in the export and no rule reads them: {', '.join(result['not_read'])}."]
    return {"go": [w["name"] for w in go], "hold": [w["name"] for w in hold], "memo": "\n".join(lines) + "\n"}
