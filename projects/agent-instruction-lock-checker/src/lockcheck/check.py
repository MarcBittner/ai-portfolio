"""Walks every order of steps the script allows, on the view that a model may skip any instruction."""
import re
from collections import deque
from dataclasses import dataclass
from itertools import pairwise

from .model import Check, Work
from .script import Condition, Move, Script, ScriptError, parse, read_condition

MAX_STATES = 20_000
State = tuple[str, tuple]


@dataclass
class Walk:
    names: list[str]
    came: dict[State, tuple[State, Move] | None]  # in the order found, so the first hit is a shortest one
    next: dict[State, list[tuple[State, Move]]]
    ended: bool

    def facts(self, state: State) -> dict:
        return dict(zip(self.names, state[1], strict=True))

    def path(self, state: State) -> list[tuple[State, Move]]:
        out = []
        while self.came[state]:
            before, move = self.came[state]
            out.append((state, move))
            state = before
        return out[::-1]


def possible(script: Script, name: str, conditions: list[Condition]) -> list:
    """One value for each group that the conditions can tell apart."""
    v = script.variables[name]
    if v.kind == "boolean":
        return [True, False]
    if v.kind == "number":
        edges = sorted({n for c in conditions for n in c.numbers.get(name, ())})
        if not edges:
            return [v.start, 1.0]
        between = [(a + b) / 2 for a, b in pairwise(edges)]
        return list(dict.fromkeys([v.start, edges[0] - 1, *edges, *between, edges[-1] + 1]))
    return list(dict.fromkeys([v.start, "some text", *sorted({t for c in conditions for t in c.texts.get(name, ())})]))


def walk(script: Script, extra: list[Condition]) -> Walk:
    conditions = [c for t in script.topics.values() for m in t.moves for c in m.locks] + extra
    names = sorted({n for c in conditions for n in c.names})
    values = {n: possible(script, n, conditions) for n in names}
    first = (script.start, tuple(script.variables[n].start for n in names))
    came: dict = {first: None}
    nxt: dict = {}
    queue = deque([first])
    while queue:
        state = queue.popleft()
        topic, held = state
        facts = dict(zip(names, held, strict=True))
        nxt[state] = []
        for m in script.topics[topic].moves:
            if m.kind == "escalate" or not m.open(facts):
                continue
            after = [facts]
            for var, source in (m.inputs if m.kind == "set" else m.sets).items():
                if var not in values:
                    continue
                after = [{**f, var: x} for f in after for x in _result(source, facts, values[var], script)]
                if len(after) > MAX_STATES:
                    return Walk(names, came, nxt, False)
            for f in after:
                new = (m.target if m.kind == "transition" else topic, tuple(f[n] for n in names))
                nxt[state].append((new, m))
                if new not in came:
                    if len(came) >= MAX_STATES:
                        return Walk(names, came, nxt, False)
                    came[new] = (state, m)
                    queue.append(new)
    return Walk(names, came, nxt, True)


def _result(source: str, facts: dict, values: list, script: Script) -> list:
    source = source.strip()
    if source in ("True", "False"):
        return [source == "True"]
    if re.fullmatch(r"-?\d+(\.\d+)?", source):
        # A fixed number may fall between the sampled values, so it is kept as it is.
        return [float(source)]
    if m := re.fullmatch(r"@variables\.(\w+)", source):
        return [facts[m[1]]] if m[1] in facts else values
    if m := re.fullmatch(r"\"([^\"]*)\"|'([^']*)'", source):
        return [m[1] if m[1] is not None else m[2]]
    return values


def show(x) -> str:
    if isinstance(x, float):
        return f"{x:g}"
    return {"": "empty", None: "not set"}.get(x, str(x)) if not isinstance(x, bool) else str(x)


def tell(w: Walk, path: list[tuple[State, Move]]) -> list[dict]:
    out, before = [], {}
    if path:
        first = next(iter(w.came))
        before = w.facts(first)
    for state, m in path:
        after = w.facts(state)
        text = f"Moves to topic {m.target}." if m.kind == "transition" else f"Runs {m.target}."
        if m.kind == "set":
            text = "The model sets a variable itself."
        news = [f"{n} becomes {show(after[n])}" for n in after if after[n] != before[n]]
        out.append({"line": m.line, "text": text + (f" {', '.join(news)}." if news else "")})
        before = after
    return out


def person_steps(w: Walk, script: Script) -> dict[State, int]:
    """Fewest steps from each state to a hand-over, counting the hand-over itself."""
    back: dict[State, list[State]] = {}
    for s, out in w.next.items():
        for new, _ in out:
            back.setdefault(new, []).append(s)
    far = {s: 1 for s in w.came if any(m.kind == "escalate" and m.open(w.facts(s)) for m in script.topics[s[0]].moves)}
    queue = deque(far)
    while queue:
        s = queue.popleft()
        for b in back.get(s, ()):
            if b not in far:
                far[b] = far[s] + 1
                queue.append(b)
    return far


def verify(script: Script, c: Check) -> Condition | None:
    """Raises ScriptError when the check names something the script does not have."""
    known = {a for t in script.topics.values() for a in t.actions}
    needs_action = c.kind in ("only_when", "from_variable") or (c.kind == "goal" and c.action != "person")
    if needs_action and c.action not in known:
        raise ScriptError(f"The script has no action called '{c.action}'")
    if c.kind == "from_variable":
        if c.variable not in script.variables:
            raise ScriptError(f"The script has no variable called '{c.variable}'")
        if not c.input:
            raise ScriptError("The rule does not say which input")
    if c.kind == "only_when" and not c.condition.strip():
        raise ScriptError("The rule does not say when the action is allowed")
    return read_condition(c.condition, set(script.variables)) if c.condition.strip() else None


def says(c: Check) -> str:
    cond = c.condition.replace("@variables.", "")
    if c.kind == "only_when":
        return f"{c.action} may run only when {cond}"
    if c.kind == "from_variable":
        return f"Input {c.input} of {c.action} must come from {c.variable}"
    if c.kind == "person_near":
        return f"From any point, a hand-over is at most {c.steps} steps away"
    what = "reach a person" if c.action == "person" else f"get to {c.action}"
    return f"A customer can {what}" + (f" when {cond}" if cond else "")


def judge(script: Script, c: Check) -> dict:
    base = {"id": c.id, "text": c.text, "kind": c.kind, "says": says(c), "steps": [], "why": ""}
    try:
        cond = verify(script, c)
    except ScriptError as e:
        return {**base, "state": "cannot run", "why": str(e)}
    moves = [(t, m) for t in script.topics.values() for m in t.moves]
    if c.kind == "from_variable":
        for _, m in moves:
            got = m.inputs.get(c.input, "nothing")
            if m.kind == "action" and m.target == c.action and got != f"@variables.{c.variable}":
                at = next((n for n in range(m.line, m.last_line + 1) if f"with {c.input}" in script.lines[n - 1]), m.line)
                who = "the model fills it in" if got == "..." else f"it gets {got}"
                return {**base, "state": "broken", "why": f"On line {at} {who}."}
        return {**base, "state": "holds"}
    if c.kind == "only_when":
        for _, m in moves:
            if m.kind == "set" and (own := sorted(cond.names & set(m.inputs))):
                return {**base, "state": "broken",
                        "why": f"The model can set {own[0]} itself on line {m.line}, so a lock on it proves nothing."}
    w = walk(script, [cond] if cond else [])
    unsure = {**base, "state": "unknown", "why": "There are too many combinations to walk them all." if not w.ended
              else "The script has lines this app does not read. They are listed under the script."}
    if c.kind == "person_near":
        far = person_steps(w, script)
        worst = next((s for s in w.came if far.get(s, c.steps + 1) > c.steps), None)
        if worst is None or not w.ended:
            return unsure if script.unread or not w.ended else {**base, "state": "holds"}
        steps = tell(w, w.path(worst))
        gone = "there is no way to a person" if worst not in far else f"a person is {far[worst]} steps away"
        return {**base, "state": "broken", "steps": steps, "why": f"In topic {worst[0]} {gone}.", "topic": worst[0]}
    ran = False
    for s in w.came:
        facts = w.facts(s)
        for m in script.topics[s[0]].moves:
            hit = m.kind == "escalate" if c.action == "person" else m.kind == "action" and m.target == c.action
            if not hit or not m.open(facts):
                continue
            ran = True
            if c.kind == "goal" and (cond is None or cond.holds(facts)):
                last = "Hands over to a person." if c.action == "person" else f"Runs {m.target}."
                return {**base, "state": "holds", "steps": [*tell(w, w.path(s)), {"line": m.line, "text": last}]}
            if c.kind == "only_when" and not cond.holds(facts):
                held = ", ".join(f"{n} is {show(facts[n])}" for n in sorted(cond.names))
                last = {"line": m.line, "text": f"Runs {m.target} while {held}."}
                return {**base, "state": "broken", "steps": [*tell(w, w.path(s)), last], "topic": s[0],
                        "why": "No lock on this action stops it. An instruction is a request, and a model can miss it."
                        if not m.locks else "The lock on this action does not cover the rule."}
    if script.unread or not w.ended:
        return unsure
    if c.kind == "goal":
        return {**base, "state": "broken", "why": "No order of steps gets there. The customer is stuck."}
    if not ran:
        return {**base, "state": "idle", "why": f"It holds only because {c.action} can never run."}
    return {**base, "state": "holds"}


def run(work: Work) -> dict:
    script = parse(work.script)
    checks = [judge(script, c) for c in work.checks]
    state = {c["id"]: c["state"] for c in checks}
    each = max(0, work.costs.person - work.costs.agent) * work.costs.finished_pct / 100
    now = ceiling = 0.0
    for c, row in zip(work.checks, checks, strict=True):
        if c.kind != "goal":
            continue
        rules_hold = all(state[r.id] == "holds" for r in work.checks
                         if r.kind in ("only_when", "from_variable") and r.action == c.action)
        row["volume"] = c.volume
        row["counts"] = c.action != "person" and row["state"] == "holds" and rules_hold
        if c.action != "person":
            ceiling += c.volume * each
            now += c.volume * each * row["counts"]
    promises = [{"line": n, "topic": t.name, "text": text} for t in script.topics.values() for n, text in t.promises]
    topics = [{"name": t.name, "line": t.line, "start": t.name == script.start, "moves": [
        {"name": m.name, "kind": m.kind, "target": m.target, "line": m.line, "lock": m.lock_text.replace("@variables.", "")}
        for m in t.moves]} for t in script.topics.values()]
    return {"checks": checks, "promises": promises, "topics": topics, "value": {"now": now, "ceiling": ceiling},
            "unread": [{"line": n, "text": t[:120]} for n, t in script.unread],
            "ready": bool(checks) and all(c["state"] == "holds" for c in checks)}
