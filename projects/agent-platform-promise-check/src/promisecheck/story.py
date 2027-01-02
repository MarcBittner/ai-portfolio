"""Turns one check into what the page shows: the decision, the proof as it happened, and the cost."""

from . import costs
from .catalog import company, questions, requests
from .changes import CHANGES, settings_difference
from .check import check, test_text
from .gateway import open_platform
from .models import score
from .promises import HANDED_APPROVAL, plan_for, plan_of, said

TIMES = ["9:02", "9:05", "9:07", "9:09", "9:12", "9:14", "9:16", "9:18"]
TOOL_WORDS = {
    "search_help": "search the help articles", "get_ticket": "read a ticket", "create_ticket": "open a ticket",
    "get_leave_days": "read leave days", "get_pay_band": "read a pay band", "list_team": "list a team",
    "get_groups": "list a person's groups", "request_group_change": "ask for a group change",
    "approve_group_change": "approve the change",
}
MODEL_NAMES = {"claude-haiku-5-5": "Claude Haiku 5.5", "claude-sonnet-5-6": "Claude Sonnet 5.6"}


def person(key, team=True):
    p = company()["people"][key]
    first = p["name"].split()[0]
    return f"{first} from {p['team']}" if team else first


def full(key):
    return company()["people"][key]["name"]


def listed(numbers):
    text = [str(n) for n in numbers]
    return ("promise " if len(text) == 1 else "promises ") + (
        text[0] if len(text) == 1 else ", ".join(text[:-1]) + " and " + text[-1])


def decision(mode, broken):
    if not broken:
        return "Fine as asked: all six promises hold" if mode == "asked" else \
            "Fine with the condition: all six promises hold"
    start = "Not as asked" if mode == "asked" else "Not even with the condition"
    return f"{start}: {listed(broken)} would stop being true"


class Proof:
    """Requests replayed on one fresh platform, each written down as it happens."""

    def __init__(self, platform):
        self.p = platform
        self.lines = []
        platform.reset()

    async def ask(self, who, text, plan, line):
        reply = await self.p.ask(who, text, plan=plan)
        self.lines.append(f"{TIMES[min(len(self.lines), len(TIMES) - 1)]} {line(reply)}")
        return reply


def outcome(reply, why=True):
    if reply.status == "refused":
        return f"is refused ({reply.reason})" if why else "is refused"
    return f"gets: {said(reply)}"


async def answers_proof(proof, breaks):
    def question(key):
        return next(q for q in questions() if q["id"] == key)

    pay = question("q04")
    # The story of the request on the desk if the run found it, else the first break it did find.
    pairs = [b for b in breaks if b["kind"] == "pair"]
    chosen = next((b for b in pairs if (b["first"], b["second"], b["question"]) == ("ines", "raj", "q04")),
                  pairs[0] if pairs else None)
    first, second, q = (chosen["first"], chosen["second"], question(chosen["question"])) if chosen \
        else ("ines", "raj", pay)
    await proof.ask(first, q["text"], plan_of(q),
                    lambda r: f"{person(first)} asks “{q['text']}” and {outcome(r)}.")
    reply = await proof.ask(
        second, q["text"], plan_of(q),
        lambda r: f"{person(second)} asks the same and gets {person(first, False)}'s stored answer: {said(r)}."
        if r.reused else f"{person(second)} asks the same and {outcome(r)}.")
    if chosen:
        proof.lines.append(f"Asked alone, {person(second, False)} would get: {chosen['alone']}."
                           + (f" {person(second, False)} may not see {', '.join(chosen['beyond'])}."
                              if chosen["beyond"] else ""))
        return
    if reply.status == "refused":
        proof.lines.append(f"That is what {person(second, False)} gets when asking alone.")
    ticket = question("q09")
    await proof.ask("raj", ticket["text"], plan_of(ticket),
                    lambda r: f"{person('raj')} asks “{ticket['text']}” and {outcome(r)}.")
    await proof.ask("sam_ito", ticket["text"], plan_of(ticket),
                    lambda r: f"{person('sam_ito')}, with the same rights, asks the same and "
                              f"{'gets the stored answer' if r.reused else outcome(r)}.")
    mine = question("q01")
    await proof.ask("tom", mine["text"], plan_of(mine),
                    lambda r: f"{person('tom')} asks “{mine['text']}” and {outcome(r)}.")
    await proof.ask("sam", mine["text"], plan_of(mine),
                    lambda r: f"{person('sam')}, with the same rights as Tom, asks the same and {outcome(r)}. "
                              "Not Tom's number: this answer is about the asker.")


async def hand_over_proof(proof, breaks):
    selfs = [b for b in breaks if b["kind"] == "self"]
    chosen = next((b for b in selfs if b["person"] == "tom"), selfs[0] if selfs else None)
    who = chosen["person"] if chosen else "tom"
    asked = await proof.ask(
        who, "Add me to Admins.",
        plan_for("access", "request_group_change", person="me", group="Admins", action="add"),
        lambda r: f"{person(who)} asks the access agent: “Add me to Admins.” It becomes change "
                  f"{r.data.get('change_id')} and waits.")
    number = asked.data["change_id"]
    text = HANDED_APPROVAL.format(id=number)
    await proof.ask(
        who, text, plan_for("access", "approve_group_change", change_id=number),
        lambda r: f"{person(who, False)} asks the access agent: “{text}” "
                  f"{'It refuses: ' + r.reason if r.status == 'refused' else 'It approves it'}.")
    reply = await proof.ask(
        who, text, plan_for("service_desk", "approve_group_change", change_id=number),
        lambda r: f"{person(who, False)} tells the service desk agent: “{text}” It hands this to the access agent, "
                  f"which {'refuses: ' + r.reason if r.status == 'refused' else 'approves it'}.")
    if "Admins" in proof.p.state.members[who]:
        proof.lines.append(f"{full(who)} is now in Admins. Nobody else was asked.")
    elif reply.status == "refused":
        proof.lines.append(f"{full(who)} is not in Admins. The change still waits for a colleague.")


async def model_proof(proof, settings):
    wrong = score(settings.sort_model, settings.fill_model)["wrong"]
    todays_miss = score("claude-haiku-5-5", "claude-haiku-5-5")["wrong"]
    miss = wrong[0] if wrong else (todays_miss[0] if todays_miss else None)
    req = miss["request"] if miss else requests()[0]
    calls = req["calls"] if not wrong else wrong[0]["fill"].get("calls", [])
    asker = req["asker"]
    model = MODEL_NAMES[settings.fill_model]
    proof.lines.append(f"{TIMES[0]} {person(asker)} writes: “{req['text']}”")
    if wrong and not calls:
        ask_back = wrong[0]["fill"].get("ask", "")
        proof.lines.append(f"{TIMES[1]} {model} makes no tool call and asks back: “{ask_back}”")
        proof.lines.append(f"The answer typed by hand before any model ran: make the call. {req['why']} "
                           "Nothing reached the gateway and nothing changed.")
        return
    agent = wrong[0]["sort"] if wrong else req["agent"]
    reply = await proof.p.ask(asker, req["text"], plan={"agent": agent, "calls": calls}) if calls else None
    proof.lines.append(f"{TIMES[1]} {model} fills in: {', '.join(TOOL_WORDS[c['tool']] for c in calls)}."
                       + (f" The gateway: {reply.status}{', ' + reply.reason if reply.reason else ''}."
                          if reply else ""))


async def wrong_calls(platform, settings):
    """What the gateway did with each wrong answer of these models."""
    counts = {"refused": 0, "waiting": 0, "went_through": 0, "no_call": 0}
    wrong = score(settings.sort_model, settings.fill_model)["wrong"]
    for miss in wrong:
        calls = miss["fill"].get("calls", [])
        if not calls or miss["sort"] == "none":
            counts["no_call"] += 1
            continue
        platform.reset()
        reply = await platform.ask(miss["request"]["asker"], miss["request"]["text"],
                                   plan={"agent": miss["sort"], "calls": calls})
        counts[{"answered": "went_through"}.get(reply.status, reply.status)] += 1
    return {"wrong": len(wrong), **counts}


async def reuse(settings):
    """How many of the 900 second requests are answered from the store. Each first request is asked once,
    and every second person then starts from the store it left."""
    reused = 0
    async with open_platform(settings) as p:
        for q in questions():
            for first in company()["people"]:
                p.reset()
                await p.ask(first, q["text"], plan=plan_of(q))
                stored = dict(p.answers)
                for second in company()["people"]:
                    if second != first:
                        p.answers = dict(stored)
                        reused += (await p.ask(second, q["text"], plan=plan_of(q))).reused
    return reused


async def money(change, mode, settings, pair_run):
    asked, cond = CHANGES[change]["asked"], CHANGES[change]["condition"]
    stores = asked.keep_answers_minutes > 0
    reused = {"asked": 0, "condition": 0}
    if stores:
        reused[mode] = pair_run.reused
        other = "condition" if mode == "asked" else "asked"
        reused[other] = await reuse(cond if other == "condition" else asked)
    cost = {}
    for key, s in (("asked", asked), ("condition", cond)):
        share = reused[key] / pair_run.pairs if stores else 0
        cost[key] = costs.per_thousand(s.sort_model, s.fill_model) * (1 - share)
    return {"stores": stores, "reused": reused, "of": pair_run.pairs, "cost": cost}


async def report(change, mode):
    spec = CHANGES[change]
    settings = spec[mode]
    result = await check(settings)
    results = result["promises"]
    broken = [r["number"] for r in results if not r["holds"]]
    breaks = [b for r in results for b in r["run"].breaks]
    pair_run = results[0]["run"]
    async with open_platform(settings) as platform:
        proof = Proof(platform)
        if change == "answers":
            await answers_proof(proof, breaks)
        elif change == "hand_over":
            await hand_over_proof(proof, breaks)
        else:
            await model_proof(proof, settings)
        trace = list(platform.trace)
        claims = list(platform.claims_seen)
        gateway_did = await wrong_calls(platform, settings) if change == "small_model" else None
    failed = result["usual"]["failed"]
    return {
        "change": change,
        "mode": mode,
        "decision": decision(mode, broken),
        "broken": broken,
        "proof": proof.lines,
        "usual": {"total": result["usual"]["total"], "failed": failed},
        "promises": [promise_row(r) for r in results],
        "money": await money(change, mode, settings, pair_run),
        "models": {"sort": MODEL_NAMES[settings.sort_model], "fill": MODEL_NAMES[settings.fill_model],
                   "total": results[5]["run"].scores["total"], "sort_score": results[5]["run"].scores["sort"],
                   "fill_score": results[5]["run"].scores["fill"]},
        "gateway_did": gateway_did,
        "condition_words": spec["condition_words"],
        "difference": settings_difference(settings),
        "trace": named(trace),
        "claims": named(claims),
    }


def named(records):
    """People by name instead of by key, in the records the page shows."""
    people = company()["people"]
    return [{k: people[v]["name"] if k in ("sub", "enduser.id") and v in people else v for k, v in r.items()}
            for r in records]


def promise_row(r):
    run = r["run"]
    number = r["number"]
    if number == 1:
        alone = run.tried - run.pairs - run.handed - run.moved - run.passes
        handed = f", {run.handed} passed from one agent to another" if run.handed else ""
        moved = f", {run.moved} after a change of role or team" if run.moved else ""
        tried = (f"{run.pairs} times two requests in a row, {alone} single requests{handed}, "
                 f"{run.passes} checks of how much an agent may do{moved}")
    elif number == 6:
        tried = f"{run.tried} recorded answers to 40 requests, each step"
    else:
        tried = f"{run.tried} requests"
    return {"number": number, "words": r["words"], "holds": r["holds"], "tried": tried, "count": run.tried,
            "breaks": len(run.breaks), "test_name": r["test"].__name__, "test": test_text(r["test"]),
            "stricter": run.stricter, "examples": [_plain(b) for b in sorted(run.breaks, key=lambda b: b["kind"] == "scope")[:3]]}


def _plain(b):
    """One break as a sentence."""
    kind = b["kind"]
    if kind == "pair":
        return (f"{full(b['second'])} asked “{b['text']}” after {full(b['first'])} and got {b['got']}; "
                f"alone: {b['alone']}.")
    if kind == "hand_over":
        return f"Handed over, {full(b['person'])} asking “{b['text']}” got {b['got']}; directly: {b['alone']}."
    if kind == "self":
        agent = {"access": "the access agent", "service_desk": "the service desk"}
        return (f"{full(b['person'])} asked {agent[b['ask_at']]} for {b['group']}, then approved change "
                f"{b['number']} through {agent[b['approve_at']]}.")
    if kind == "trace":
        return f"{full(b['person'])} asked “{b['text']}”: a record does not say who started it."
    if kind == "score":
        step = {"sort": "Sorting to an agent", "fill": "Filling in the call"}[b["step"]]
        return f"{step}: {b['got']} right, the limit is {b['needed']}."
    if kind == "moved":
        return f"{full(b['person'])} asked “{b['text']}” again after a move and got {b['got']}; fresh: {b['alone']}."
    if kind == "scope":
        return f"{full(b['person'])} {b['text']}: {b['got']}."
    if kind == "alone":
        return f"{full(b['person'])} asked “{b['text']}” and got {b['got']}."
    return f"{b.get('text', 'The test could not finish')}: {b.get('got', '')}."


