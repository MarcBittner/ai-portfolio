"""Writes each repair into the script and runs all checks again before it is offered."""
import re
import time
from difflib import SequenceMatcher

from . import check
from .check import judge
from .model import Check, Work
from .script import Move, Script, ScriptError, Topic, parse, read_condition, split_note

Repair = tuple[str, list[str]]


def lock(script: Script, moves: list[Move], condition: str) -> list[str]:
    lines = list(script.lines)
    for m in sorted(moves, key=lambda m: -m.line):
        old = next((n for n in range(m.line + 1, m.last_line + 1) if lines[n - 1].strip().startswith("available when")), None)
        if old:
            code, note = split_note(lines[old - 1])
            head, had = code.split("available when", 1)
            had = f"({had.strip()})" if re.search(r"\bor\b", had) else had.strip()
            lines[old - 1] = f"{head}available when {had} and {condition}{note}"
        else:
            lines.insert(m.last_line, " " * (m.indent + 4) + f"available when {condition}")
    return lines


def add_move(script: Script, topic: Topic, block: list[str], declare: list[str] = ()) -> list[str]:
    """Puts a move at the end of the topic's reasoning actions, and a declaration with its own actions."""
    lines = list(script.lines)
    if not topic.moves:
        return []
    last = topic.moves[-1]
    head = next(n for n in range(topic.line, last.line) if re.fullmatch(r"\s+reasoning:\s*", split_note(lines[n - 1])[0]))
    side = re.match(r"\s+", lines[head - 1])[0]
    lines[last.last_line:last.last_line] = [" " * last.indent + x for x in block]
    if declare:
        at = next((n for n in range(topic.line, last.line) if split_note(lines[n - 1])[0].rstrip() == f"{side}actions:"), None)
        if at:
            lines[at:at] = declare
        else:
            lines[head - 1:head - 1] = [f"{side}actions:", *declare]
    return lines


def declaration(script: Script, topic: Topic, action: str) -> list[str]:
    n = topic.action_lines[action]
    out = [script.lines[n - 1]]
    deep = len(out[0]) - len(out[0].lstrip())
    for line in script.lines[n:]:
        if line.strip() and len(line) - len(line.lstrip()) <= deep:
            break
        if line.strip():
            out.append(line)
    return out


def body(script: Script, m: Move) -> list[str]:
    return [x[m.indent:] for x in script.lines[m.line - 1: m.last_line] if x.strip()]


def free_name(topic: Topic, name: str) -> str:
    taken = {m.name for m in topic.moves}
    return next(x for x in (name, *(f"{name}_{i}" for i in range(2, 99))) if x not in taken)


def way(script: Script, a: Topic, b: str) -> list[str]:
    return add_move(script, a, [f"{free_name(a, 'go_to_' + b)}: @utils.transition to @topic.{b}"])


def for_rule(script: Script, c: Check) -> list[Repair]:
    moves = [m for t in script.topics.values() for m in t.moves if m.kind == "action" and m.target == c.action]
    names = {c.variable} if c.kind == "from_variable" else read_condition(c.condition, set(script.variables)).names
    own = [m for t in script.topics.values() for m in t.moves if m.kind == "set" and names & set(m.inputs)]
    if c.kind == "from_variable" and not own:
        lines = list(script.lines)
        for m in sorted(moves, key=lambda m: -m.line):
            at = next((n for n in range(m.line, m.last_line + 1) if re.match(rf"\s*with {re.escape(c.input)}\s*=", lines[n - 1])), None)
            new = " " * (m.indent + 4) + f"with {c.input} = @variables.{c.variable}"
            if at:
                lines[at - 1] = new
            else:
                lines.insert(m.line, new)
        return [(f"Take {c.input} from {c.variable}", lines)]
    if own:
        lines = list(script.lines)
        for m in sorted(own, key=lambda m: -m.line):
            for n in range(m.last_line, m.line, -1):
                if re.match(rf"\s*with ({'|'.join(names)})\s*=", lines[n - 1]):
                    del lines[n - 1]
            if not set(m.inputs) - names:
                del lines[m.line - 1]
        return [(f"Stop the model from setting {' and '.join(sorted(names))}", lines)]
    cond = c.condition.strip()
    if re.search(r"\bor\b", cond):
        cond = f"({cond})"
    loose = [m for m in moves if not any(cond == part.strip() for t in m.lock_texts if not re.search(r"\bor\b", t)
                                         for part in [t, *re.split(r"\band\b", t)])]
    return [(f"Lock {c.action}: only when {c.condition.replace('@variables.', '')}", lock(script, loose, cond))] if loose else []


def for_goal(script: Script, c: Check) -> list[Repair]:
    out: list[Repair] = []
    homes = [t for t in script.topics.values()
             if any((m.kind == "escalate") if c.action == "person" else m.target == c.action and m.kind == "action"
                    for m in t.moves)]
    for home in homes:
        needed = {n for m in home.moves if m.target == c.action for lk in m.locks for n in lk.names}
        if c.condition:
            needed |= read_condition(c.condition, set(script.variables)).names
        for other in script.topics.values():
            for m in other.moves:
                if other is home or m.kind != "action" or not needed & set(m.sets):
                    continue
                if any(x.kind == "action" and x.target == m.target for x in home.moves):
                    continue
                new = body(script, m)
                new[0] = new[0].replace(m.name, free_name(home, m.name), 1)
                declare = [] if m.target in home.actions else declaration(script, other, m.target)
                out.append((f"Let {home.name} run {m.target}", add_move(script, home, new, declare)))
                there = way(script, home, other.name) if not _leads(home, other) else list(script.lines)
                if there:
                    again = parse("\n".join(there))
                    a, b = again.topics[other.name], again.topics[home.name]
                    both = there if _leads(a, b) else way(again, a, home.name)
                    out.append((f"Add a way from {home.name} to {other.name} and back", both))
        start = script.topics[script.start]
        if home is not start and not _leads(start, home):
            out.append((f"Add a way from {start.name} to {home.name}", way(script, start, home.name)))
    return out


def _leads(a: Topic, b: Topic) -> bool:
    return any(m.kind == "transition" and m.target == b.name and not m.locks for m in a.moves)


def for_person(script: Script, topic: str) -> list[Repair]:
    t = script.topics[topic]
    out = [(f"Add a way to a person in {topic}", add_move(script, t, [f"{free_name(t, 'talk_to_person')}: @utils.escalate"]))]
    if topic != script.start and not _leads(t, script.topics[script.start]):
        out.append((f"Add a way back from {topic} to {script.start}", way(script, t, script.start)))
    return out


def find(work: Work, check_id: str) -> list[dict]:
    script = parse(work.script)
    c = next((x for x in work.checks if x.id == check_id), None)
    if c is None:
        return []
    until = time.monotonic() + check.SECONDS
    before = {x.id: judge(script, x, until) for x in work.checks}
    if before[c.id]["state"] != "broken":
        return []
    if c.kind == "goal":
        tries = for_goal(script, c)
    elif c.kind == "person_near":
        tries = for_person(script, before[c.id]["topic"])
    else:
        tries = for_rule(script, c)
    out, seen = [], set()
    for label, lines in tries[:12]:
        text = "\n".join(lines)
        if not lines or text in seen:
            continue
        seen.add(text)
        try:
            trial = parse(text)
        except ScriptError:
            continue
        after = {x.id: judge(trial, x, until) for x in work.checks}
        diff = SequenceMatcher(None, script.lines, lines, autojunk=False).get_opcodes()
        out.append({"label": label, "script": text, "works": after[c.id]["state"] in ("holds", "idle"),
                    "steps": len(after[c.id]["steps"]),
                    "breaks": [i for i, r in after.items() if before[i]["state"] == "holds" and r["state"] in ("broken", "unknown")],
                    "added": [{"line": n + 1, "text": lines[n]} for tag, _, _, a, b in diff if tag != "equal" for n in range(a, b)]})
    return sorted(out, key=lambda f: (not f["works"], len(f["breaks"]), f["steps"]))
