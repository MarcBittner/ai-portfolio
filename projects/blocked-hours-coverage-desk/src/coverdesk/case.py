"""The case a manager takes to leadership, in plain words. Each number comes from the replay."""

from .replay import Plan
from .tables import Data


def hours(n: float) -> str:
    n = round(n)
    return f"{n:,} hour" + ("" if n == 1 else "s")


def write_case(data: Data, plan: Plan, summary: dict, rules: dict) -> list[dict]:
    weeks = f"{summary['weeks']:g} weeks"
    worst = max(summary["sites"], key=lambda s: s["today"] / s["staff"])
    saved = summary["today"] - summary["lost"]
    steps = [f"{name} starts at {at}" for name, at in plan.starts.items()]
    if plan.approval == "donor":
        steps.append("only apps that touch donor records need approval")
    if plan.desk:
        steps.append("an outside desk takes European mornings")
    if plan.hire:
        steps.append("we hire a specialist in London")
    if plan.after != "none":
        who = "our own on-call rota" if plan.after == "team" else "an outside line"
        people = "1 person" if plan.page_people == 1 else f"{plan.page_people} people"
        steps.append(f"{who} answers when nobody is at work and a problem blocks {people} or more")
    met = f"{summary['replyMet']:.0%} of tickets"
    target = f"a first reply within {plan.reply_hours:g} working hours"
    problem = (f"In {weeks} of tickets, staff lost {hours(summary['today'])} of working time to IT problems. "
               f"{worst['site']}, with {worst['staff']} people, lost {hours(worst['today'])} of it. "
               + (f"Under this plan {met} get {target}, so that target does not show the problem."
                  if summary["replyMet"] >= 0.9 else f"Under this plan only {met} get {target}."))
    limit = f"our limit of {plan.goal:g} hours per 100 staff a week"
    if not steps:
        ask = "No change is chosen yet."
        effect = "Pick a step in the plan first."
    else:
        ask = "I propose: " + "; ".join(steps) + f". It costs {summary['cost']:,.0f} a year."
        effect = (f"On the same tickets the loss falls from {hours(summary['today'])} to {hours(summary['lost'])}."
                  if saved > 0 else "On the same tickets it gives back no time.")
        if summary["over"]:
            effect += f" Still over {limit}: {', '.join(summary['over'])}."
        elif saved > 0:
            effect += f" Each site is then inside {limit}."
    line = []
    times = f"{rules['donorTickets']} time" + ("" if rules["donorTickets"] == 1 else "s")
    if rules["outside"]:
        if plan.vendor_donor:
            line.append(f"This plan lets an outside firm open donor records, {times} in this log. "
                        "I advise against it.")
        elif rules["donorHours"] >= 0.5:
            line.append(f"An outside firm does not open donor records. That costs {rules['donorHours']:g} hours in "
                        f"{weeks}, and I would keep it.")
        else:
            line.append(f"An outside firm does not open donor records. In {weeks} that cost no time worth naming.")
    line += [b for b in summary["breaks"] if "donor" not in b]
    if summary["cost"] > plan.budget:
        line.append(f"The plan is over the budget of {plan.budget:,.0f} a year.")
    line.append("This replays old tickets. It does not know next month's, and it assumes "
                "the team works on tickets first.")
    return [{"label": "The problem", "text": problem}, {"label": "What I ask for", "text": ask},
            {"label": "What it gives back", "text": effect},
            {"label": "What to know before you decide", "text": " ".join(line)}]
