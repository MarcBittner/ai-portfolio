"""The Monday note: what is decided, in sentences built from the replay, for the teams and the boss."""

from .replay import Rule

KINDS = {"new_test": "write the first test for {}", "stronger_test": "make the tests on {} check more",
         "steady_test": "make {} steady", "working_env": "give {} an environment that works every time"}


def repair_text(repair: dict) -> str:
    return KINDS[repair["kind"]].format(repair["target"])


def rule_text(rule: Rule) -> str:
    parts = ["a test failed"] if rule.failed else []
    if rule.reruns == "hold":
        parts.append("a test passed only on a rerun")
    if rule.reruns == "excuse":
        parts.append(f"a test passed only on a rerun, unless it needed one in {rule.flicker_percent}% or more of its "
                     "earlier releases")
    if rule.unproven:
        parts.append("a flow has no test that passed" + ("" if rule.reruns == "accept" else " first time"))
    if not parts:
        return "Hold nothing."
    where = "a flow the release changed" if rule.scope == "changed" else "a changed flow or any other tested flow"
    return f"Hold a release when, on {where}, " + ", or ".join(parts) + "."


def _good(n: int) -> str:
    return f"{n} good release" + ("" if n == 1 else "s")


def monday_note(out: dict, plan: dict, rule: Rule) -> str:
    t = out["totals"]
    lines = [f"Release gate, replayed over {t['releases']} shipped releases and {t['escapes']} escaped defects",
             "", f"Rule: {rule_text(rule)}"]
    if rule.done:
        lines.append(f"Replayed as if {len(rule.done)} repairs had already been in place.")
    if rule.teams_off:
        lines.append(f"Switched off for: {', '.join(x['team'] for x in out['teams'] if not x['on']) or 'nobody'}.")
    lines.append(f"It would have stopped {t['stopped']} of {t['escapes']} escaped defects ({t['sev1_stopped']} of "
                 f"{t['sev1']} Sev 1) and held {t['good_held']} of {t['good']} good releases.")
    lines += ["", "By team, with the gate on:"]
    for x in out["teams"]:
        lines.append(f"- {x['team']}: " + {
            "on": f"switch it on. Stops {x['stopped']} of {x['escapes']}, holds {_good(x['good_held'])}.",
            "repair": f"not yet. Stops {x['stopped']} of {x['escapes']}, but {x['holds']} holds cost at least what that saves.",
            "blind": f"this rule stops none of its escaped defects ({x['escapes']}).",
            "off": f"leave it off. No escaped defect, {_good(x['good_held'])} held."}[x["advice"]])
    if out["waiting"]:
        lines += ["", "Waiting this week:"]
        for w in out["waiting"]:
            why = " ".join(r["text"] for r in w["reasons"])
            word = "HOLD" if w["held"] else "GO"
            lines.append(f"- {w['release']} ({w['team']}): {word}. " + (
                f"The gate is off for this team. If it were on: {why}" if w["gate_off"] and why
                else why or " ".join(["Nothing in the rule stops it.", *(f"Not proven: {x}" for x in w["unproven"])])))
    if plan["chosen"]:
        lines += ["", f"Repairs for {plan['days_used']:g} engineer days:"]
        lines += [f"- {repair_text(c)} ({c['days']:g} days, about {c['gain']:g} hours)" for c in plan["chosen"]]
        lines.append(f"After that the gate pays off for: {', '.join(plan['teams_on'])}.")
    lines += ["", ("This is a look back at a few releases, not a forecast. Held means somebody would have looked, "
                   "not that they would have found the defect.")]
    return "\n".join(lines)
