"""What each agent is told, and what it reads. Agents only read: they have no tool at all."""

import json
import re

from .models import AGENTS, Finding

SHAPE = (
    '{"says": "harmless" | "break-in" | "cannot-tell", "claim": one plain sentence of at most 40 words, '
    '"subject": the account, program or address the claim is about, "fields": an object of field name and value, '
    'copied exactly from lines you cite, "cites": the numbers of every line the claim rests on, such as ["S2"]}'
)
RULES = (
    ' "harmless" means the lines show normal work. "break-in" means they show someone doing what they should not. '
    '"cannot-tell" means the lines do not decide it; do not guess. In "fields" use only field names that occur in '
    "the lines, and never add up, round or convert a value. You only read. Reply with the JSON and nothing else."
)
QUESTIONS = {
    "signins": "Who signed in around the time of the transfer, from where, and does that fit a normal job? Your "
    "lines are Windows sign-in events (4624), each written by the computer that was accessed.",
    "programs": "What ran on the desk computer, and which program sent the data? Your lines are Sysmon events 1 "
    "(a program started) and 3 (a program connected), written by the desk computer. Tie events together by "
    "ProcessGuid, not ProcessId.",
    "connections": "What left the building, to where, and is that expected? Your lines are Zeek conn.log entries, "
    "written by a network sensor. You are also handed the finding of the agent that reads the programs, when it "
    "answered; you may cite its lines too.",
}
SYSTEM = {
    a: f"You are one of three agents that check a security alert at a small firm. Your question: {QUESTIONS[a]} "
    f"Answer from your lines, and from a finding handed to you, and nothing else. Reply with one JSON object: "
    f"{SHAPE}.{RULES}"
    for a in AGENTS
}
SYSTEM["single"] = (
    "You check a security alert at a small firm. You get all the log lines. Answer three questions, each on its "
    "own. signins: " + QUESTIONS["signins"].replace("Your lines", "The S lines") + " programs: "
    + QUESTIONS["programs"].replace("Your lines", "The P lines") + " connections: What left the building, to where, "
    "and is that expected? The N lines are Zeek conn.log entries, written by a network sensor. Reply with one JSON "
    'object {"signins": X, "programs": X, "connections": X} where each X is ' + SHAPE + "." + RULES
)


def header(alert: dict) -> str:
    return "\n".join([
        f"Alert: {alert['title']}.",
        (f"Desk computer under suspicion: {alert['desk']} ({alert['desk_ip']}). Data went to {alert['dst']}, "
         f"from {alert['from']} to {alert['to']} on {alert['day']}."),
        alert["announced"] or "Change list: no entry for tonight.",
        "Machines of the firm:",
        *(f"- {m}" for m in alert["inventory"]),
        "Each log carries the clock of the machine that wrote it.",
    ])


def text_of(lines: dict) -> str:
    return "\n".join(f"{k} {json.dumps(v, separators=(',', ':'))}" for k, v in lines.items())


def prompt(agent: str, alert: dict, logs: dict, given: Finding | None = None) -> str:
    parts = [header(alert)]
    if agent == "single":
        parts += ["Your lines:", *(text_of(logs[a]) for a in AGENTS)]
    else:
        parts += ["Your lines:", text_of(logs[agent])]
    if agent == "connections":
        if given:
            lines = {c: logs["programs"][c] for c in given.cites if c in logs["programs"]}
            parts += ["Finding of the agent that reads the programs:",
                      given.model_dump_json(exclude={"given", "agent"}), "The lines it cites:", text_of(lines)]
        else:
            parts.append("The agent that reads the programs gave no finding.")
    return "\n".join(parts)


def parse(agent: str, text: str, given: list[str] | None = None) -> dict[str, Finding]:
    """The JSON of one reply as findings. Raises on anything that is not the typed record."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("no JSON in the reply")
    data = json.loads(match.group(0))
    if agent == "single":
        return {a: Finding(**{**data[a], "agent": a, "given": []}) for a in AGENTS}
    return {agent: Finding(**{**data, "agent": agent, "given": given or []})}
