"""The rule: compare what a person holds with what the new team's rule gives."""

from . import data


class Refused(Exception):
    pass


def partners(right):
    for first, second, rule in data.FORBIDDEN_PAIRS:
        if right == first:
            yield second, rule
        elif right == second:
            yield first, rule


def build(person_id, held, decisions):
    """`held` is what the six tools report. `decisions` answers open questions with "take" or "keep"."""
    person = data.PEOPLE[person_id]
    old, new = person["old"], person["new"]
    target = set(data.EVERYONE) | set(data.TEAMS[new])
    give = [r for r in data.RIGHTS if r in target - held]
    stays = [r for r in data.RIGHTS if r in target & held]
    leaving = [r for r in data.RIGHTS if r in held - target]
    ruled = set(data.TEAMS[old])

    def clash(right):
        return next((rule for other, rule in partners(right) if other in target), None)

    take, ask = [], []
    for right in leaving:
        rule = clash(right)
        when = f"{data.week_date(data.MONDAY)}, before the new right is given" if rule else f"on {data.week_date(data.HANDOVER_END)}"
        line = {"right_key": right, "rule": rule, "when": when}
        if right not in ruled:
            answer = decisions.get(right)
            if answer == "keep":
                line["when"] = f"stays, review on {data.week_date(data.HANDOVER_END)}"
            elif answer is None:
                line["when"] = f"if you take it away: {when}"
        if right in ruled:
            line["why"] = f"The rule for {old} gave it. The rule for {new} does not."
            take.append(line)
            continue
        grant = person["by_hand"].get(right)
        if grant:
            who, day, note = grant
            line["why"] = f"Given by hand by {who} on {data.long_date(day)}, {note}."
        else:
            line["why"] = "No team rule gives it and nobody wrote down who did."
        line["keep_blocked"] = f"Cannot be kept. {rule}" if rule else None
        ask.append(line)

    open_keys = {line["right_key"] for line in ask}
    for right, answer in decisions.items():
        if right not in open_keys:
            raise KeyError(right)
        if answer == "keep" and clash(right):
            raise Refused(f"{data.RIGHTS[right]} cannot be kept. {clash(right)}")

    for line in take + ask:
        line.update(_label(line["right_key"]))
    return {
        "take": take,
        "ask": ask,
        "give": [
            {**_label(r), "right_key": r, "when": f"on {data.week_date(data.MONDAY)}",
             "why": "Everyone gets it." if r in data.EVERYONE else f"The rule for {new} gives it."}
            for r in give
        ],
        "stays": [{**_label(r), "right_key": r} for r in stays],
    }


def _label(right):
    return {"right": data.RIGHTS[right], "tool": data.TOOLS[data.tool_of(right)][0]}


def taken(plan, decisions):
    return [line["right_key"] for line in plan["take"]] + [
        line["right_key"] for line in plan["ask"] if decisions.get(line["right_key"]) == "take"
    ]


def seats(held, plan, decisions):
    """Tools where a paid seat opens or closes once the whole move is through."""
    after = (held | {line["right_key"] for line in plan["give"]}) - set(taken(plan, decisions))
    before_tools = {data.tool_of(r) for r in held}
    after_tools = {data.tool_of(r) for r in after}
    return after_tools - before_tools, before_tools - after_tools


def money(held, plan, decisions):
    opened, closed = seats(held, plan, decisions)
    return {"added": sum(data.TOOLS[t][1] for t in opened), "freed": sum(data.TOOLS[t][1] for t in closed)}


def mark_seats(held, plan, decisions):
    """Put the price on one line per tool, as if every open question were answered with "take"."""
    everything = {line["right_key"]: "take" for line in plan["ask"]}
    opened, closed = seats(held, plan, {**everything, **decisions})
    for key, tools, text in (("give", opened, "new seat, +${} a month"), ("take", closed, "frees ${} a month")):
        pending = set(tools)
        for line in plan[key] + (plan["ask"] if key == "take" else []):
            tool = data.tool_of(line["right_key"])
            if tool in pending and decisions.get(line["right_key"]) != "keep":
                line["seat"] = text.format(data.TOOLS[tool][1])
                pending.discard(tool)
