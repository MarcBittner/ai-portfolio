"""The whole way of work at one setting, and what moved since another."""

from .judge import judge

PHRASE = {"channel": "picking the sales channel", "approve": "the approval", "grade": "the condition grade",
          "minimum": "the minimum price", "visit": "the inspection visit", "export": "the export check",
          "split": "the whole-or-split choice"}
NUMBER = ["no", "one", "two", "three", "four", "five", "six", "seven"]
CLAUSES = [
    ("rule", "need only a rule", "needs only a rule"),
    ("rule_part", "can take a rule for the clear items", "can take a rule for the clear items"),
    ("agent", "are worth an AI agent", "is worth an AI agent"),
    ("redesign", "should be redesigned", "should be redesigned"),
    ("leave", "are best left alone", "is best left alone"),
    ("cannot", "cannot be told yet", "cannot be told yet"),
]
SHORT = {"rule": "a rule", "rule_part": "a rule for the clear items", "agent": "an AI agent",
         "redesign": "redesign", "leave": "leave it", "cannot": "cannot tell yet"}


def verdicts(steps, allowed):
    out = []
    for step in steps:
        verdict = judge(step, allowed)
        shown = {k: v for k, v in verdict.items() if k != "rule"}
        out.append({"id": step.id, "name": step.name, "person": step.person, "minutes": step.minutes,
                    "wait_days": step.wait_days, "per_month": round(step.per_month),
                    "reason_words": round(step.reason_words), **shown})
    return out


def headline(results):
    counts = {kind: sum(s["answer"] == kind for s in results) for kind, _, _ in CLAUSES}
    parts = [f"{counts[k]} {one if counts[k] == 1 else many}" for k, many, one in CLAUSES if counts[k]]
    text = f"{len(results)} steps. {', '.join(parts)}."
    channel = next((s for s in results if s["id"] == "channel"), None)
    if channel and channel["answer"] == "rule":
        text += (" The step everybody wants an agent for, picking the sales channel, "
                 f"is one of the {NUMBER[counts['rule']]} rules.")
    elif channel and channel["answer"] == "rule_part":
        text += (" The step everybody wants an agent for, picking the sales channel, still needs no agent: "
                 "a rule takes the clear items and a person the rest.")
    return text


def describe(step):
    if step["answer"] == "rule_part":
        rest = round(100 * step["to_person"])
        return f"a rule for {100 - rest} of 100 items (a person gets {rest})"
    return SHORT[step["answer"]]


def report(steps, allowed, before=None):
    results = verdicts(steps, allowed)
    out = {"allowed": allowed, "steps": results, "headline": headline(results),
           "hours": round(sum(s["hours"] for s in results), 1),
           "wait_days": round(sum(s["wait_saved_days"] for s in results), 1), "moved": ""}
    if before and before != allowed:
        old = report(steps, before)
        changes = [f"{PHRASE[a['id']]} went from {describe(a)} to {describe(b)}"
                   for a, b in zip(old["steps"], results) if a["answer"] != b["answer"]]
        what = "; ".join(changes) if changes else "no answer moved"
        out["moved"] = (f"From {before} to {allowed} wrong in 100: {what}. "
                        f"Hours saved a month: {old['hours']:.1f} before, {out['hours']:.1f} now.")
    return out
