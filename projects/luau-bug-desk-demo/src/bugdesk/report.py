from collections import Counter

from .rules import PLACES, check, read_log


def diagnose(said: str, script: str, place: str, log: str) -> dict:
    findings = check(script, place)
    lines = read_log(log)
    for f in findings:
        f["in_log"] = any(f["rule"] in x["rules"] for x in lines)
    findings.sort(key=lambda f: (not f["in_log"], f["rank"], f["lines"][0]))
    return {"findings": findings, "log": lines, "reply": _reply(findings, lines),
            "escalation": None if findings else _escalation(said, place, log, lines)}


def _where(lines: list[int]) -> str:
    return ("line " if len(lines) == 1 else "lines ") + ", ".join(map(str, lines))


def _reply(findings: list[dict], log: list[dict]) -> str:
    if not findings:
        out = ["Thanks for the report. I could not find the cause from the script alone."]
        out += [f"Your log says: {x['meaning']}" for x in log]
        out.append("Could you send the steps that make it happen, the device you saw it on, and a copy of the place "
                   "with only the broken part? I am also passing it to engineering with what I have.")
        return "\n\n".join(out)
    first, rest = findings[0], findings[1:]
    out = [f"Thanks for the report. Start here ({_where(first['lines'])}): {first['title'].lower()}.",
           first["why"], "Try this:\n\n" + first["fix"]]
    if rest:
        out.append("While you are in there:\n" + "\n".join(f"- {f['title']} ({_where(f['lines'])})" for f in rest))
    out.append("Test it with a local server and two players, then tell me what you see.")
    return "\n\n".join(out)


def _escalation(said: str, place: str, log: str, read: list[dict]) -> str:
    return "\n".join([
        "For engineering",
        f"Reported: {said.strip() or 'not given'}",
        f"Script: {PLACES[place]}",
        f"Output: {log.strip()[:600] or 'none sent'}",
        "Ruled out: " + ", ".join(sorted(["loops without a pause", "unguarded saves", "client and server mix-ups",
                                          "trusted remote values", "unchecked Touched"])),
        "Not yet known: steps to reproduce, device, whether it happens in an empty place.",
    ])


def themes(reports: list[dict]) -> list[dict]:
    count: Counter = Counter()
    for r in reports:
        count.update({f["page"] for f in check(r["script"], r["place"])} or {"No rule yet: read by a person"})
    return [{"page": page, "reports": n} for page, n in sorted(count.items(), key=lambda x: (-x[1], x[0]))]
