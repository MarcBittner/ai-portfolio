"""The check. Plain code, no agent: it follows each finding back to log lines and counts who wrote them.

Order of the rules:
1. A cited line must exist and must be one that agent was given.
2. Every field in the finding must equal that field in a cited line.
3. "break-in" needs lines of two machines, one of them not the computer under suspicion.
4. "harmless" needs all three questions answered "harmless", no contradicting line, two machines,
   and a line from the computer that received the data. The sensor shows only that data left, not why.
5. Everything else goes to a person, with the one thing that is missing.
"""

from .lines import MACHINE_AT, PREFIX, writer
from .models import AGENTS, Finding, Result

QUESTION = {"signins": "who signed in", "programs": "what ran", "connections": "what left the building"}
NAME = {"signins": "sign-in", "programs": "program", "connections": "connection"}
SAID = {"harmless": "harmless", "break-in": "a break-in", "cannot-tell": "cannot tell"}


def line_name(line_id: str) -> str:
    log = next(k for k, p in PREFIX.items() if line_id.startswith(p))
    return f"{NAME[log]} line {line_id[1:]}"


def _refusals(agent: str, found: dict[str, Finding], lines: dict, single: bool) -> list[str]:
    f = found[agent]
    handed = {c for g in f.given if g in found for c in found[g].cites}
    allowed = set(lines) if single else {k for k in lines if k.startswith(PREFIX[agent])} | handed
    why = []
    for c in f.cites:
        if c not in lines:
            why.append(f"cites {c}, a line that does not exist")
        elif c not in allowed:
            why.append(f"cites {c}, a line it was not given")
    cited = [lines[c] for c in f.cites if c in lines] + [lines[c] for c in handed if c in lines]
    for key, value in f.fields.items():
        if not any(key in line and str(line[key]) == value for line in cited):
            why.append(f"says {key} is {value}, which no cited line says")
    if f.says != "cannot-tell" and not f.cites and not handed:
        why.append("cites no line")
    return why


def _trace(agent: str, ok: dict[str, Finding]) -> set[str]:
    """Its own lines, plus the lines of a finding it was given when both say the same."""
    f = ok[agent]
    out = set(f.cites)
    for g in f.given:
        if g in ok and g != agent and ok[g].says == f.says:
            out |= set(ok[g].cites)
    return out


def _contradiction(alert: dict, lines: dict, used: set[str]) -> str:
    """A connection to the same address by a program that the harmless lines do not mention."""
    known = {lines[c].get("ProcessGuid") for c in used}
    if not known - {None}:
        return ""
    for key, line in lines.items():
        to_same = line.get("DestinationIp") == alert["dst"] and writer(line) == alert["desk"]
        if to_same and line.get("ProcessGuid") not in known:
            return key
    return ""


def _machine(name: str, desk: str) -> str:
    return f"{name} (the computer under suspicion)" if name == desk else name


def _witness_line(alert: dict, ok: dict, traces: dict, lines: dict, single: bool) -> str:
    if not ok:
        return "No finding passed the check, so there is no witness at all."
    says = max(("break-in", "harmless", "cannot-tell"), key=lambda s: sum(f.says == s for f in ok.values()))
    same = [a for a in AGENTS if a in ok and ok[a].says == says]
    if len(same) < 2:
        return "The findings do not agree, so their number proves nothing."
    n = len(same)
    who = f"{n} findings of one agent" if single else f"{n} agents"
    lead = f"{who} say {SAID[says]}"
    used = set().union(*(traces[a] for a in same))
    if not used:
        return f"{lead}, but they rest on no line at all."
    machines = sorted({writer(lines[c]) for c in used})
    if len(used) == 1:
        return (f"{lead}, but all {n} rest on 1 line, written by {_machine(machines[0], alert['desk'])}. "
                f"That is one witness, not {n}.")
    if len(machines) == 1:
        return (f"{lead}, but every line behind them was written by {_machine(machines[0], alert['desk'])}. "
                f"That is one witness, not {n}.")
    for key in sorted(used):
        sharing = sum(key in traces[a] for a in same)
        if sharing > 1 and writer(lines[key]) == alert["desk"]:
            return (f"{lead}. {sharing} of them rest on the same line ({line_name(key)}), written by the computer "
                    f"under suspicion: on that line they are one witness, not {sharing}. In all, "
                    f"{len(machines)} machines wrote the lines: {', '.join(machines)}.")
    names = ", ".join(_machine(m, alert["desk"]) for m in machines)
    return f"{lead}. Their lines were written by {len(machines)} different machines: {names}."


def check(alert: dict, found: dict[str, Finding], lines: dict[str, dict], single: bool = False) -> Result:
    refused = {a: why for a in found if (why := _refusals(a, found, lines, single))}
    ok = {a: f for a, f in found.items() if a not in refused}
    traces = {a: sorted(c for c in _trace(a, ok) if c in lines) for a in ok}
    desk, dst = alert["desk"], alert["dst"]

    def result(verdict: str, used: set[str], missing: str = "") -> Result:
        return Result(verdict=verdict, missing=missing, traces=traces, refused=refused,
                      witnesses=sorted({writer(lines[c]) for c in used}),
                      witness_line=_witness_line(alert, ok, traces, lines, single))

    def two_machines(used: set[str]) -> bool:
        machines = {writer(lines[c]) for c in used}
        return len(machines) >= 2 and bool(machines - {desk})

    everything = {c for t in traces.values() for c in t}
    breaking = [a for a in ok if ok[a].says == "break-in"]
    broken = {c for a in breaking for c in traces[a]}
    if breaking and two_machines(broken):
        return result("break-in", broken)

    for a in AGENTS:
        if a not in found:
            return result("person", everything, f"An answer to the question {QUESTION[a]}. Nobody gave one.")
    for a in AGENTS:
        if a in refused:
            return result("person", everything,
                          f"A checked answer to the question {QUESTION[a]}. The one given was refused: "
                          f"it {refused[a][0]}.")
    if breaking:
        return result("person", everything,
                      "A second machine. A finding says break-in, but only one machine wrote what it rests on.")
    for a in AGENTS:
        if ok[a].says == "cannot-tell":
            return result("person", everything,
                          f"An answer to the question {QUESTION[a]}. The lines did not decide it.")
    if key := _contradiction(alert, lines, everything):
        return result("person", everything,
                      f"An explanation for {line_name(key)}: it shows another program sending to the same address.")
    if not two_machines(everything):
        return result("person", everything, "A line from a second machine that the suspect cannot write to.")
    receiver = MACHINE_AT.get(dst)
    if receiver is None or receiver not in {writer(lines[c]) for c in everything}:
        return result("person", everything,
                      f"A record from the computer that received the data at {dst}. The sensor shows that data "
                      "left, not why.")
    return result("harmless", everything)
