"""Which of the four answers a step gets. Every answer is settled by a count on its own past decisions."""

from dataclasses import dataclass
from datetime import date

from .rules import FEATURES, common, fit

# Set on 40 made steps and counted on 40 others (see count.py).
PAYBACK_MONTHS = 12
# Two people differ about twice as often as either of them is wrong.
PAIR_FACTOR = 2
# Plain slips alone make two people differ this often in 100, whatever the limit chosen.
SLIP_FLOOR = 12
NEAR_WRONG_IN_100 = 10
# The older rule has to miss this often on recent items before a change of policy is believed.
CHANGE_WRONG_IN_100 = 15
MIN_COVER = 0.5
# Assumed, not measured.
BUILD_HOURS = {"rule": 16, "agent": 60}
CHECK_MINUTES = 3
MIN_PAIRS = 30
LONG_WAIT_DAYS = 1.0

WORDS = {"rule": "A rule", "rule_part": "A rule, in part", "agent": "An AI agent", "redesign": "Redesign",
         "leave": "Leave it", "cannot": "Cannot tell yet"}


@dataclass
class Step:
    id: str
    name: str
    cases: list
    doubles: list
    minutes: float
    wait_days: float
    per_month: float
    free_text: bool = True
    person: str = ""
    reason_words: float = 0.0


def within(wrong, n, allowed):
    return wrong * 100 <= allowed * n


def pays_back(step, kind):
    hours = step.per_month * step.minutes / 60
    return hours > 0 and BUILD_HOURS[kind] / hours <= PAYBACK_MONTHS


def leave_sum(step, kind):
    hours = step.per_month * step.minutes / 60
    months = BUILD_HOURS[kind] / hours if hours else 0
    return (f"{step.per_month:.0f} cases a month × {step.minutes:.0f} minutes = {hours:.1f} hours a month. "
            f"Building takes about {BUILD_HOURS[kind]} hours: {months:.0f} months to pay back, "
            f"over the {PAYBACK_MONTHS} allowed.")


def contrast(cases):
    """Two items with the same form, different notes and different decisions, as close together in time as any."""
    seen, best = {}, None
    for i, row in enumerate(cases):
        key = tuple(row.get(f) for f in FEATURES)
        for j, other in seen.get(key, []):
            differs = other["decision"] != row["decision"] and other.get("note") != row.get("note")
            if differs and (best is None or i - j < best[0]):
                best = (i - j, [other, row])
        seen.setdefault(key, []).append((i, row))
    return best[1] if best else None


def policy_change(step, older_rule, newer_size):
    """A rule learned from recent items alone that repeats a held part the older rule cannot."""
    cases = step.cases
    for window in (newer_size, newer_size * 3 // 4, newer_size // 2):
        recent = cases[-window:]
        cut = window * 3 // 5
        train, held = recent[:cut], recent[cut:]
        if len(held) < 30:
            continue
        rule = fit(train)
        wrong = rule.wrong(held)
        most = common(train)
        old_wrong_held = older_rule.wrong(held)
        if wrong * 100 > NEAR_WRONG_IN_100 * len(held) or wrong >= sum(r["decision"] != most for r in held):
            continue
        if old_wrong_held * 100 < CHANGE_WRONG_IN_100 * len(held) or old_wrong_held < 2 * wrong:
            continue
        before, index = older_rule, 0
        for _ in range(2):
            new_wrong = [rule.predict(r) != r["decision"] for r in cases]
            old_wrong = [before.predict(r) != r["decision"] for r in cases]
            total = sum(new_wrong)
            best = (total, 0)
            for i in range(len(cases) - len(held)):
                total += old_wrong[i] - new_wrong[i]
                if total < best[0]:
                    best = (total, i + 1)
            # The change is the first item from there on that only the newer rule repeats.
            index = next((i for i in range(best[1], len(cases)) if old_wrong[i] and not new_wrong[i]), best[1])
            if index < 50:
                break
            before = fit(cases[:index])
        if index >= 50 and rule.wrong(cases[:index]) * 100 > NEAR_WRONG_IN_100 * index:
            return {"rule": rule, "before": before, "index": index, "held": len(held), "held_wrong": wrong}
    return None


def nice_day(iso, index):
    return f"{date.fromisoformat(iso):%-d %B %Y}" if iso else f"item {index + 1}"


def judge(step, allowed):
    cases = step.cases
    newer_size = len(cases) // 3
    older, newer = cases[:-newer_size], cases[-newer_size:]
    n = len(newer)
    monthly = step.per_month * step.minutes / 60
    differ = sum(a != b for a, b in step.doubles)
    pairs = len(step.doubles)
    rule = fit(older)
    wrong = rule.wrong(newer)
    most = common(older)
    most_wrong = sum(r["decision"] != most for r in newer)
    out = {"score": [n - wrong, n], "score_older": [len(older) - rule.wrong(older), len(older)],
           "common": [n - most_wrong, n], "common_answer": most, "doubles": [differ, pairs],
           "older_lines": rule.lines(), "lines": [], "hours": 0.0, "wait_saved_days": 0.0, "to_person": 1.0}

    def answer(kind, why, **more):
        out.update(answer=kind, word=WORDS[kind], why=why, **more)
        return out

    def automated(share):
        out.update(to_person=1 - share, hours=monthly * share, wait_saved_days=step.wait_days * share)

    if not pays_back(step, "rule"):
        total = leave_sum(step, "rule")
        return answer("leave", ["Too little time to pay back even a rule.", total], sum=total)

    beats = wrong < most_wrong
    options = {r["decision"] for r in cases}
    if not beats and len(options) <= 2 and within(most_wrong, n, allowed) and step.wait_days >= LONG_WAIT_DAYS:
        refused = [r["value_usd"] for r in older if r["decision"] != most]
        seen = sorted({r["value_usd"] for r in cases})
        below = [v for v in seen if not refused or v < min(refused)]
        limit = below[-1] if below else 0
        over = sum(r["value_usd"] > limit for r in newer)
        missed = sum(r["decision"] != most for r in newer if r["value_usd"] <= limit)
        share = 1 - over / n
        automated(share)
        yes = sum(r["decision"] == most for r in cases)
        return answer("redesign", [
            f"{yes:,} of {len(cases):,} past answers were “{most}”, after {step.wait_days:.1f} days of waiting.",
            f"Ask only above {limit:,} dollars: {over} of {n} newer items still go to a person.",
            f"Below that limit, {missed} newer items were answered otherwise.",
        ], why_redesign="almost never no", limit=limit, below_limit_refused=missed)

    may_differ = max(PAIR_FACTOR * allowed, SLIP_FLOOR)
    if pairs >= MIN_PAIRS and differ * 100 > may_differ * pairs:
        return answer("redesign", [
            f"Two people decided {differ} of {pairs} double-checked items differently.",
            f"With {allowed} wrong in 100 allowed, up to {may_differ} in 100 may differ.",
            "Settle the policy first. Neither a rule nor an agent has one right answer to learn.",
        ], why_redesign="people disagree")

    if within(wrong, n, allowed) and beats:
        automated(1)
        return answer("rule", [
            f"The rule from the older {len(older)} items repeats {n - wrong} of the newer {n}.",
            f"Always answering “{most}” would repeat {n - most_wrong}.",
        ], lines=rule.lines(), rule=rule, score_all=n - wrong)

    change = policy_change(step, rule, newer_size)
    if change:
        new = change["rule"]
        day = nice_day(cases[change["index"]].get("date"), change["index"])
        held, missed = change["held"], change["held_wrong"]
        changed = {"index": change["index"], "date": day, "older_lines": change["before"].lines(),
                   "old_rule_score": [n - wrong, n]}
        why = [f"The policy changed on {day}: the older rule repeats only {n - wrong} of the newer {n}.",
               f"A rule from the newer items alone repeats {held - missed} of {held} it did not see."]
        if not within(missed, held, allowed):
            why.append(f"That is still more than {allowed} wrong in 100. Confirm the new rule and write it down.")
            return answer("redesign", why, why_redesign="policy changed", changed=changed, lines=new.lines(),
                          score=[held - missed, held])
        automated(1)
        return answer("rule", why, lines=new.lines(), rule=new, score=[held - missed, held],
                      score_all=n - new.wrong(newer), changed=changed)

    if wrong * 100 <= NEAR_WRONG_IN_100 * n and beats:
        trusted = []
        for i in range(len(rule.branches) + 1):
            mine = [r for r in older if rule.line_of(r) == i]
            if mine and within(rule.wrong(mine), len(mine), allowed):
                trusted.append(i)
        covered = [r for r in newer if rule.line_of(r) in trusted]
        share = len(covered) / n
        if share >= MIN_COVER and within(rule.wrong(covered), len(covered), allowed):
            automated(share)
            lines = rule.lines()
            handed = [f"{line.split(':')[0]}: a person decides." for i, line in enumerate(lines) if i not in trusted]
            kept = handed + [line for i, line in enumerate(lines) if i in trusted]
            rest = round(100 * (1 - share))
            return answer("rule_part", [
                f"The whole rule repeats {n - wrong} of {n}: too many misses for {allowed} in 100.",
                (f"Its safe lines take {100 - rest} of 100 items and repeat "
                 f"{len(covered) - rule.wrong(covered)} of {len(covered)}. A person gets {rest}."),
            ], lines=kept)

    if beats and wrong * 100 <= NEAR_WRONG_IN_100 * n and pairs >= MIN_PAIRS and wrong * pairs <= differ * n:
        return answer("redesign", [
            f"The best short rule misses {wrong} of {n}. Two people differ on {differ} of {pairs}.",
            "The misses are no more than your own slips, so an agent has nothing more to learn.",
            f"Cut the slips with a checklist, or allow more than {allowed} in 100.",
        ], why_redesign="people slip")

    best = [f"The best short rule repeats {n - wrong} of {n}. Always “{most}” repeats {n - most_wrong}."]
    if pairs < MIN_PAIRS:
        return answer("cannot", best + [f"Only {pairs} items were decided twice.",
                                        f"Cannot tell yet: have {MIN_PAIRS} items decided twice."])
    if not step.free_text:
        return answer("redesign", best + ["People agree, but what decides is not written down.",
                                          "Put it on the form first."], why_redesign="not written down")
    if not pays_back(step, "agent"):
        total = leave_sum(step, "agent")
        return answer("leave", ["No rule fits, and an agent would not pay back.", total], sum=total)
    saved = max(step.minutes - CHECK_MINUTES, 0) * step.per_month / 60
    out.update(hours=saved, to_person=0.0)
    return answer("agent", best + [
        f"Two people agree on {pairs - differ} of {pairs}, so what decides is in the written note.",
        "Worth a trial. First test it on the two items below.",
    ], pair=contrast(cases))
