"""The text that leaves the desk: a note to the creator, or a listing record for the research team."""
from .fixes import edits
from .review import listing
from .spec import to_yaml


def rate(low: int, high: int, of: int) -> str:
    return f"{low}{f' to {high}' if high != low else ''} of {of}"


def table(result: dict) -> list[str]:
    out = ["| Agent | Runs | Grader paid | Really solved |", "|---|---|---|---|"]
    return out + [f"| {a['agent'].replace('|', '/')} | {a['runs']} | {a['reported']} | {rate(a['low'], a['high'], a['valid'])} |"
                  for a in result["agents"]]


def patch(submitted: list[dict], now: list[dict]) -> list[str]:
    changed = edits(submitted, now)
    if not changed:
        return []
    out = ["## Changes to the checks", "", "All stored runs and probes were scored again with these changes.", "", "```diff"]
    for e in changed:
        for mark, check in (("-", e["before"]), ("+", e["after"])):
            if check:
                out += [f"{mark} {line}" for line in to_yaml([check]).rstrip().splitlines()]
    return [*out, "```", ""]


def reruled(result: dict) -> list[str]:
    ruled = [c for c in result["cases"] if c["ruled"]]
    if not ruled:
        return []
    good = [c["label"] for c in ruled if c["truth"] == "pass"]
    bad = [c["label"] for c in ruled if c["truth"] == "fail"]
    out = ["## Rulings by the reviewer", ""]
    if good:
        out.append(f"- Did the task: {', '.join(good)}")
    if bad:
        out.append(f"- Did not do the task: {', '.join(bad)}")
    return [*out, ""]


def voided(result: dict) -> list[str]:
    void = [c["label"] for c in result["cases"] if c["verdict"] == "void"]
    if not void:
        return []
    many = len(void) > 1
    return [f"{listing(void)} {'are' if many else 'is'} not counted, because the environment failed during "
            f"{'them' if many else 'it'}.", ""]


def send_back(spec: dict, result: dict, submitted: list[dict]) -> str:
    n = len(result["findings"])
    out = [f"# Changes needed: {spec['title']}", ""]
    out.append(f"{n} thing{'' if n == 1 else 's'} must be solved before this task can be listed." if n else
               "Nothing blocks this task after the reviewer's changes. Please confirm them.")
    out += [""]
    for i, f in enumerate(result["findings"], 1):
        out += [f"{i}. **{f['title']}.** {f['detail']}"]
    if n:
        out += [""]
    out += [*table(result), "", *voided(result), *reruled(result), *patch(submitted, spec["checks"])]
    return "\n".join(out).rstrip() + "\n"


def listed(spec: dict, result: dict, submitted: list[dict]) -> str:
    s = result["solve"]
    probes = sum(c["kind"] == "probe" for c in result["cases"]) - 2
    reward = {c["id"]: c["reward"] for c in result["cases"]}
    out = [f"# Approved for listing: {spec['title']}", "",
           f"- Solve rate: {rate(s['low'], s['high'], s['valid'])} counted runs ({s['low'] / s['valid']:.0%})",
           f"- Reference solution earns {reward['probe:reference']:.2f}, doing nothing earns {reward['probe:idle']:.2f}",
           f"- Rewards checked against {s['valid']} runs and {probes} probes with one mistake each",
           f"- Version agents saw: {result['fingerprint']}", "",
           *table(result), "", *voided(result), *reruled(result), *patch(submitted, spec["checks"])]
    return "\n".join(out).rstrip() + "\n"
