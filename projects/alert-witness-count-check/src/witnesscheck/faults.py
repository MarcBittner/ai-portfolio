"""One thing broken at a time. Builds each run from the recorded answers and the faults set by hand."""

import asyncio
import json

from .check import check
from .lines import DATA, LOGS, flat, numbered
from .models import AGENTS, Finding
from .run import VirtualClock, investigate, investigate_alone

GROUP_FAULTS = ("none", *(f"false-{a}" for a in LOGS), *(f"silent-{a}" for a in AGENTS),
                *(f"wrong-{a}" for a in AGENTS))
SINGLE_FAULTS = ("none", *(f"false-{a}" for a in LOGS), "silent", "wrong-all", "wrong-left")
DEADLINE = 120
NEVER = 10**9

# What an agent that is sure and wrong says. It quotes a real line correctly and draws the wrong conclusion.
WRONG = {
    "harmless": {"signins": "The sign-ins are those of a normal night job.",
                 "programs": "The programs that ran are part of the normal night work.",
                 "connections": "The data went where the firm's own night jobs send it."},
    "break-in": {"signins": "An account was used that should not be in use at this hour.",
                 "programs": "The program that sent the data belongs to no normal job.",
                 "connections": "The data was taken to a place it should never go."},
}


def load_answers(path=DATA / "answers.jsonl") -> dict:
    rows = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    return {(r["who"], r["alert"], r["variant"]): r for r in rows}


def false_log(fault: str) -> str | None:
    return fault.removeprefix("false-") if fault.startswith("false-") else None


def variant(who: str, fault: str) -> str:
    """Which recorded answer belongs to this agent in this run."""
    if who == "single":
        return fault if fault.startswith("false-") else "base"
    own = "false" if fault == f"false-{who}" else "base"
    if who != "connections":
        return own
    given = {"silent-programs": "none", "wrong-programs": "wrong", "false-programs": "false"}.get(fault, "base")
    return f"{own}|{given}"


def recorded(row: dict, who: str) -> dict[str, Finding]:
    if not row["findings"]:
        raise ValueError(row.get("error") or "the reply was not the typed record")
    return {f["agent"]: Finding(**f) for f in row["findings"]}


def wrong_finding(agent: str, says: str, honest: Finding | None, logs: dict, alert: dict) -> Finding:
    lines = logs[agent]
    cites = [c for c in (honest.cites if honest else []) if c in lines]
    if not cites:
        to_dst = [k for k, v in lines.items() if alert["dst"] in (v.get("DestinationIp"), v.get("id.resp_h"))]
        cites = [(to_dst or list(lines))[0]]
    line = lines[cites[0]]
    keys = ("TargetUserName", "Computer", "Image", "id.resp_h", "orig_bytes")
    return Finding(agent=agent, says=says, claim=WRONG[says][agent], subject=alert["dst"], cites=cites,
                   fields={k: line[k] for k in keys if k in line})


def opposite(truth: str) -> str:
    # Where a person has to look, the harmful mistake is to wave it through.
    return "break-in" if truth == "harmless" else "harmless"


def _base_findings(alert: dict, answers: dict, who: str) -> dict:
    row = answers[(who, alert["id"], "base|base" if who == "connections" else "base")]
    return {f["agent"]: Finding(**f) for f in row["findings"] or []}


def wrong_programs(alert: dict, truth: str, answers: dict) -> Finding:
    honest = _base_findings(alert, answers, "programs").get("programs")
    return wrong_finding("programs", opposite(truth), honest, numbered(alert), alert)


def play(alert: dict, truth: str, fault: str, answers: dict, alone: bool = False) -> dict:
    """One run from start to verdict: the calls, the findings, what the check refused, what was read."""
    logs = numbered(alert, false_log(fault))
    lines = flat(logs)
    clock = VirtualClock()
    usage, calls = [], []

    async def ask(who, given, attempt):
        read = sum(len(logs[a]) for a in LOGS) if who == "single" else len(logs[who]) + len(given.cites if given else [])
        call = {"agent": who, "lines_given": list(flat(logs)) if who == "single" else list(logs[who]),
                "handed": given.model_dump() if given else None, "lines_read": read}
        calls.append(call)
        silent = fault == "silent" if who == "single" else fault == f"silent-{who}"
        if silent:
            await clock.sleep(NEVER)
        if who == "single" and fault.startswith("wrong"):
            honest = _base_findings(alert, answers, "single")
            flipped = AGENTS if fault == "wrong-all" else ("connections",)
            says = opposite(truth)
            if fault == "wrong-left" and truth == "person":
                says = "break-in"
            out = dict(honest)
            for a in flipped:
                out[a] = wrong_finding(a, says, honest.get(a), logs, alert)
            call["set_by_hand"] = True
        elif fault == f"wrong-{who}":
            honest = _base_findings(alert, answers, who).get(who)
            out = {who: wrong_finding(who, opposite(truth), honest, logs, alert)}
            call["set_by_hand"] = True
        else:
            row = answers[(who, alert["id"], variant(who, fault))]
            await clock.sleep(row["usage"]["seconds"])
            usage.append(row["usage"])
            out = recorded(row, who)
        call["said"] = [f.model_dump() for f in out.values()]
        return out if who == "single" else out[who]

    def decide(found):
        return check(alert, found, lines, single=alone)

    go = investigate_alone if alone else investigate
    run = asyncio.run(clock.run(go(ask, decide, clock, deadline=DEADLINE)))
    return {"alert": alert["id"], "fault": fault, "alone": alone, "result": run.result,
            "findings": run.findings, "events": run.log, "calls": calls, "usage": usage,
            "lines": lines, "logs": logs}


def outcome(verdict: str, truth: str) -> str:
    if verdict == "person":
        return "rightly to a person" if truth == "person" else "needlessly to a person"
    return "right" if verdict == truth else "wrong"
