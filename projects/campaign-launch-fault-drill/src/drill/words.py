"""Say what happened on one path, in the words of the teams."""
from .play import Failure, Found, State
from .spec import Spec, Step


def worker(spec: Spec) -> str:
    return f"{spec.one[:1].upper()}{spec.one[1:]} worker"


def lanes(spec: Spec) -> list[str]:
    return [worker(spec), *dict.fromkeys(s.team for s in spec.steps)]


def at(spec: Spec, step: Step, answer: int) -> str:
    return f" at {spec.steps[spec.index(step.uses)].decision[answer - 1]}" if step.uses and answer else ""


def headline(spec: Spec, f: Failure, end: State) -> str:
    step = spec.steps[spec.index(f.step)]
    if f.rule == "twice":
        return f"One {spec.one}, but the {step.makes} exists {('twice', 'three times')[len(end.made[spec.index(f.step)]) > 2]}"
    if f.rule == "left":
        return f"The {spec.one} is called off, but the {step.makes} stays"
    if f.rule == "over":
        return f"The {step.makes} is given back more often than it was made"
    if f.rule == "seen":
        return f"Shoppers see the {step.makes}, then it is taken back"
    if f.rule == "bare":
        gone = [spec.steps[spec.index(n)].makes for n in step.needs if not end.made[spec.index(n)]]
        return f"The {step.makes} is up without the {' and the '.join(gone)}"
    held = [(s.team, a) for i, s in enumerate(spec.steps) if s.uses == f.step for a, _ in end.made[i]]
    first = held[0]
    other = next(h for h in held if h[1] != first[1])
    return f"{first[0]} works with {step.decision[first[1] - 1]}, {other[0]} with {step.decision[other[1] - 1]}"


def holds(spec: Spec, st: State, team: str) -> list[dict]:
    out = []
    for i, s in enumerate(spec.steps):
        if s.team != team or s.decision:
            continue
        for n, (a, _) in enumerate(st.made[i]):
            out.append({"text": f"{s.makes}{at(spec, s, a)}", "bad": n > 0})
        if st.over[i]:
            out.append({"text": f"{s.makes}: one release too many", "bad": True})
    return out


def _made(spec: Spec, i: int, before: State, after: State) -> str:
    s, was, now = spec.steps[i], before.made[i], after.made[i]
    if len(now) > len(was):
        a = next(a for a, _ in now if [x for x, _ in now].count(a) > [x for x, _ in was].count(a))
        if was:
            return f"{s.team} makes another {s.makes}{at(spec, s, a)}. The call has no key, so it looks new."
        return f"{s.team} makes the {s.makes}{at(spec, s, a)}."
    if was:
        return f"{s.team} knows the key and returns the {s.makes} it already has{at(spec, s, was[0][0])}."
    return f"{s.team} knows this {spec.one} was canceled and makes nothing."


def _off(spec: Spec, before: State, after: State) -> str:
    if after.phase not in ("undo", "undone"):
        return ""
    text = f" The {spec.one} is called off."
    if (before.unanswered or after.unanswered) and spec.unanswered_step == "skip":
        text += f" {spec.steps[before.at].team} never answered, and the worker does not cancel there."
    return text


def _canceled(spec: Spec, i: int, before: State, after: State) -> str:
    s, was, now = spec.steps[i], before.made[i], after.made[i]
    if s.cancel_by == "amount":
        if was:
            return f"{s.team} gives the {s.makes} back."
        return f"{s.team} gives the {s.makes} back although there is none left. The call names an amount, so it cannot tell."
    if not was:
        return f"{s.team} finds nothing to cancel" + (" and remembers the cancel." if after.closed[i] else ".")
    stays = f" The worker has no id for the other one, so {len(now)} stays." if now else ""
    return f"{s.team} takes the {s.makes} away.{stays}"


def _event(spec: Spec, action: str, before: State, after: State) -> dict | None:
    if action.startswith("late"):
        i, _ = before.late[int(action.split(":")[1])]
        return {"team": spec.steps[i].team, "kind": "late", "text": f"The slow call arrives only now. {_made(spec, i, before, after)}"}
    i = before.at
    s = spec.steps[i]
    if action == "skip":
        if not before.made[i]:
            return None
        why = "The worker never got an id, so it cannot cancel" if s.cancel else "There is no call that takes it back"
        return {"team": s.team, "kind": "stuck", "text": f"{why}. The {s.makes} stays."}
    if action.startswith("cancel"):
        lost = action == "cancel-lost-reply"
        return {"team": s.team, "kind": "lost" if lost else "cancel",
                "text": _canceled(spec, i, before, after) + (" The reply is lost, so the worker cancels again." if lost else "")}
    if action == "ask-again":
        d = spec.index(s.uses)
        now = spec.steps[d].decision[after.answers[d] - 1]
        return {"team": spec.steps[d].team, "kind": "call", "text": f"The answer is gone after the restart. The worker asks again and gets {now}."}
    if s.decision and action == "ok":
        kept = "The worker saves the answer." if s.save_answer else "The worker keeps the answer only in memory."
        n = min(before.asked[i] + 1, len(s.decision))
        return {"team": s.team, "kind": "call", "text": f"{s.team} answers {s.decision[n - 1]}. {kept if i + 1 < len(spec.steps) else ''}".strip()}
    if action == "ok":
        return {"team": s.team, "kind": "call", "text": _made(spec, i, before, after)}
    off = _off(spec, before, after)
    if action == "refused":
        return {"team": s.team, "kind": "refused", "text": f"{s.team} says no.{off}"}
    if action == "lost-call":
        return {"team": s.team, "kind": "dropped", "text": f"The call never arrives. The worker gets no answer.{off}"}
    if action == "slow-call":
        return {"team": s.team, "kind": "slow", "text": f"The call hangs on the way. The worker stops waiting.{off}"}
    did = f"{s.team} answers." if s.decision else _made(spec, i, before, after)
    if action == "crash":
        return {"team": s.team, "kind": "crash", "text": f"{did} The worker stops before it writes this down, and starts again."}
    return {"team": s.team, "kind": "lost", "text": f"{did} The reply is lost.{off}"}


def events(spec: Spec, found: Found) -> list[dict]:
    out = []
    for action, before, after in found.path:
        if e := _event(spec, action, before, after):
            i = before.late[int(action.split(":")[1])][0] if action.startswith("late") else before.at
            s = spec.steps[spec.index(spec.steps[i].uses) if action == "ask-again" else i]
            path = s.cancel if action.startswith("cancel") else "" if action == "skip" else s.call
            out.append(e | {"fault": action in FAULTS, "path": path, "holds": holds(spec, after, s.team)})
    return out


FAULTS = {
    "lost-reply": "let the call through, drop the reply", "lost-call": "drop the call",
    "slow-call": "hold the call back and deliver it after everything else", "crash": "let the call through, then stop the worker before it saves",
    "refused": "answer 409", "cancel-lost-reply": "let the cancel through, drop the reply",
}


def rest(spec: Spec, f: Failure, st: State) -> list[dict]:
    """What every team still has when the path ends, with what should not be there marked."""
    out = []
    called_off = st.phase in ("undo", "undone")
    first = next((a for i, s in enumerate(spec.steps) if f.rule == "mismatch" and s.uses == f.step for a, _ in st.made[i]), 0)
    for i, s in enumerate(spec.steps):
        for n, (a, _) in enumerate(st.made[i]):
            odd = f.rule == "mismatch" and s.uses == f.step and a != first
            out.append({"team": s.team, "text": f"{s.makes}{at(spec, s, a)}", "bad": called_off or n > 0 or odd})
        if st.over[i]:
            out.append({"team": s.team, "text": f"{s.makes}: one release too many", "bad": True})
    return out


def drill(spec: Spec, found: Found) -> list[str]:
    """The same faults as instructions for a test proxy."""
    calls: dict[str, int] = {}
    out = []
    for action, before, _ in found.path:
        if action.startswith("late") or action == "skip":
            continue
        s = spec.steps[before.at]
        s = spec.steps[spec.index(s.uses)] if action == "ask-again" else s
        path = s.cancel if action.startswith("cancel") else s.call
        calls[path] = calls.get(path, 0) + 1
        if action in FAULTS:
            out.append(f"{s.team}, {path}, call {calls[path]}: {FAULTS[action]}")
    return out


def proof(spec: Spec, f: Failure) -> str:
    """What must be true after the drill once the change is in."""
    s = spec.steps[spec.index(f.step)]
    return {
        "twice": f"exactly one {s.makes} for the {spec.one}", "left": f"no {s.makes} for a {spec.one} that was called off",
        "over": f"the {s.makes} is given back no more often than it was made", "seen": f"a {spec.one} that shoppers may have seen is finished",
        "bare": f"no {s.makes} without the {' and the '.join(spec.steps[spec.index(n)].makes for n in s.needs)}",
        "mismatch": f"every team works with the same answer from {s.team}",
    }[f.rule]
