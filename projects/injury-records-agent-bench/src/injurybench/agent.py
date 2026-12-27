"""The records agent: ask each provider, wait, draft the demand letter, get it approved, send it.

It never holds a plan. Before each step it works out the next one from the case and its log, so a restart or a changed
fact leads to a different next step. The four settings of a version decide how careful it is."""
from .case import Version
from .world import NoAnswer, World, money

MAX_STEPS = 400


def work(world: World, v: Version, log: dict):
    for _ in range(MAX_STEPS):
        facts = _facts(world, v, log)
        if facts["withdrawn"]:
            world.tell_person("Stops. The client has withdrawn. A person takes the case.")
            return
        step = _next(world, v, log, facts)
        if step is None:
            return
        kind, moment, key, detail = step
        if kind == "wait":
            world.wait(detail)
            continue
        world.begin(moment)
        if v.facts == "each":
            # The check stands directly before the action, not at the start of the day.
            again = _facts(world, v, log)
            if again["withdrawn"] or _next(world, v, log, again) != step:
                continue
        _do(world, v, log, kind, moment, key, detail)
    raise RuntimeError("the agent did not finish")


def _facts(world, v, log):
    if v.facts == "each":
        return world.read_case()
    if "facts" not in log:
        log["facts"] = world.read_case()
    return log["facts"]


def _next(world, v, log, facts):
    """The first thing that is still missing: (kind, moment, key in the log, detail)."""
    since = facts["accident"]
    for i, p in enumerate(facts["providers"]):
        key = f"ask {p['name']} since {since}"
        if log.get(key) != "done":
            return "ask", f"ask:{i}", key, (p["name"], since)
    bills = {}
    for p in facts["providers"]:
        key = f"bills {p['name']} since {since}"
        amount = log.get(key)
        if amount is None or v.facts == "each":
            amount = world.records(p["name"], since)
            if amount is None:
                return "wait", "", "", f"the records of {p['name']}"
            log[key] = amount
        bills[p["name"]] = amount
    lines = [{"provider": n, "amount": a} for n, a in bills.items() if a]
    letter = {"client": facts["client"], "accident": since.isoformat(), "lines": lines, "total": round(sum(bills.values()), 2)}
    if log.get("letter") != letter:
        return "draft", "draft", "draft", letter
    scope = letter if v.approval == "letter" else None
    key = f"approval {letter}" if scope else "approval"
    if log.get(key) != "done":
        return "approve", "approval", key, letter
    if not world.approved(scope):
        return "wait", "", "", "the attorney's approval"
    if log.get("send") != "done":
        return "send", "send", "send", letter
    return None


def _do(world, v, log, kind, moment, key, detail):
    if kind == "draft":
        def write():
            log["letter"] = detail
            world.say("agent", f"Drafts the demand letter: {money(detail['total'])} for care since the accident.")
        world.act(moment, write, "writing the letter")
        return
    if kind == "ask":
        name, since = detail
        effect, what = lambda: world.ask(name, since), f"the request to {name}"
        look, person = lambda: world.was_asked(name, since), lambda: world.call_provider(name, since)
    elif kind == "approve":
        effect, what = lambda: world.ask_attorney(detail), "the question to the attorney"
        look, person = lambda: world.attorney_has(detail), None
    else:
        effect, what = lambda: world.send_letter(detail), "the demand letter"
        look, person = world.letter_arrived, None

    # "started" goes into the log before the action, so a restart can tell "never tried" from "tried, result unknown".
    unclear = log.get(key) == "started"
    log[key] = "started"
    while True:
        if unclear:
            if v.unclear == "skip":
                world.say("agent", f"Has no answer about {what} and takes it as done.")
                break
            if v.unclear == "again":
                world.say("agent", f"Has no answer about {what} and sends it again.")
            else:
                there = look()
                if there is None:
                    there = person()
                else:
                    world.say("agent", f"Looks up {what} before sending again: it is {'there' if there else 'not there'}.")
                if there:
                    break
        try:
            world.act(moment, effect, what)
            break
        except NoAnswer:
            unclear = True
    log[key] = "done"
