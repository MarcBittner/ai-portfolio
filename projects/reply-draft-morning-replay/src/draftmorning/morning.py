"""The same morning twice: without drafts and with them. Every time in TIMES is an assumption."""

import json
import random
from functools import lru_cache
from pathlib import Path

from .check import check
from .clock import Job, Stage, simulate

DATA = Path(__file__).parent / "data"
PEOPLE, PROMISE_MINUTES, PROMISE_IN_100 = 4, 30, 80
CHOICES = {"sample": "One in 20, after it went out",
           "marked": "The ones the check marks, before they go out",
           "all": "Every draft, before it goes out"}
SAMPLE_EVERY = 20
ANEW_IN_100 = 10  # drafts a person throws away and writes again, for tone or a missing question
MORNINGS = 200
RUSH_SHARE = 0.6
TIMES = {"read": 1.0, "rule": 2.0, "order": 1.0, "write": 2.0, "close": 1.0,
         "check_draft": 1.5, "close_draft": 0.5, "second_read": 2.5, "mend": 3.0}
BY_HAND = ("read", "rule", "order", "write", "close")
WITH_DRAFT = ("read", "check_draft", "close_draft")
ANEW = ("read", "check_draft", "rule", "order", "write", "close")


def load(name):
    return json.loads((DATA / name).read_text())


@lru_cache
def pages():
    return load("pages.json")


def seen_by_check(message):
    """The check never gets the right answer or what the customer wants."""
    return {key: message[key] for key in ("shop", "text", "picture", "orders")}


@lru_cache
def morning_set(name="messages"):
    """Messages, drafts, the check's reasons and the hand verdicts for the page or the put-away set."""
    messages = load(f"{name}.json")
    drafts = load("drafts.json" if name == "messages" else "heldout_drafts.json")
    if name == "messages":
        drafts.update(load("planted.json"))
    reasons = {m["id"]: check(seen_by_check(m), drafts[m["id"]], pages()) for m in messages}
    return messages, drafts, reasons


def verdicts():
    return load("verdicts.json")


def _minutes(parts, rng):
    return sum(TIMES[p] * rng.uniform(0.6, 1.4) for p in parts)


def _arrivals(messages, seed):
    if seed == 0:
        return [m["minute"] for m in messages]
    rng = random.Random(f"arrive{seed}")
    return rush(rng, len(messages))


def rush(rng, count):
    """A made-up busy opening: six in ten arrive in the first half hour, the rest over the next ninety minutes."""
    early = round(count * RUSH_SHARE)
    return sorted([rng.uniform(0, 30) for _ in range(early)] + [rng.uniform(30, 120) for _ in range(count - early)])


def _result(done, jobs, right):
    n = len(jobs)
    waits = [done.sent[j.key] - j.arrival for j in jobs]
    return {"minutes": done.busy / n, "in_time": 100 * sum(w <= PROMISE_MINUTES for w in waits) / n,
            "right": right, "longest_wait": max(waits)}


def without_drafts(seed=0, name="messages"):
    messages, _, _ = morning_set(name)
    jobs = [Job(m["id"], at, [Stage("desk", _minutes(BY_HAND, random.Random(f"{seed}{m['id']}hand")))])
            for m, at in zip(messages, _arrivals(messages, seed))]
    record = load("team_record.json")
    return _result(simulate(jobs, {"desk": PEOPLE}), jobs, 100 * record["right"] / record["of"])


def with_drafts(choice, seed=0, catch=1.0, anew=ANEW_IN_100, name="messages"):
    """One morning with drafts. `catch` is the chance that the second reader sees what is wrong."""
    messages, _, reasons = morning_set(name)
    wrong, money = set(verdicts()["wrong"]), set(verdicts()["wrong_money"])
    # Drafts thrown away look wrong to the eye. A wrong refund reads well, so it is never among them.
    sound = [m["id"] for m in messages if m["id"] not in wrong]
    random.Random(f"anew{seed}").shuffle(sound)
    rewritten = set(sound[: round(anew * len(messages) / 100)])
    jobs, read, caught = [], [], set()
    for n, (m, at) in enumerate(zip(messages, _arrivals(messages, seed)), 1):
        key = m["id"]
        rng = random.Random(f"{seed}{key}draft")
        stages = [Stage("desk", _minutes(ANEW if key in rewritten else WITH_DRAFT, rng))]
        second = random.Random(f"{seed}{key}second")
        before = choice == "all" or (choice == "marked" and reasons[key])
        after = choice == "sample" and n % SAMPLE_EVERY == 0
        if before or after:
            read.append(key)
            parts = ("second_read", "mend") if key in wrong else ("second_read",)
            stages.append(Stage("lead", _minutes(parts, second), holds_answer=before))
            if before and key in wrong and second.random() < catch:
                caught.add(key)
        jobs.append(Job(key, at, stages))
    done = simulate(jobs, {"desk": PEOPLE, "lead": 1})
    out = _result(done, jobs, 100 * (len(jobs) - len(wrong & {j.key for j in jobs} - caught)) / len(jobs))
    in_set = money & {j.key for j in jobs}
    out.update(read=read, stopped=sorted(in_set & caught), wrong_refunds_sent=len(in_set - caught),
               anew=len(rewritten))
    return out


def _spread(rows, key):
    return [min(r[key] for r in rows), max(r[key] for r in rows)]


def gain_ends_at(choice, mornings=50):
    """The first share of drafts written anew, in 100, at which drafts no longer save a minute."""
    hand = sum(without_drafts(s)["minutes"] for s in range(1, mornings + 1)) / mornings
    for share in range(101):
        if sum(with_drafts(choice, s, anew=share)["minutes"] for s in range(1, mornings + 1)) / mornings >= hand:
            return share
    return None


def build(mornings=MORNINGS):
    """Worked out once: the spread over many mornings, where the gain ends, and a reader who misses."""
    seeds = range(1, mornings + 1)
    hand = [without_drafts(s) for s in seeds]
    out = {"mornings": mornings, "without": {k: _spread(hand, k) for k in ("minutes", "in_time")}, "choices": {}}
    for choice in CHOICES:
        runs = [with_drafts(choice, s) for s in seeds]
        tired = [with_drafts(choice, s, catch=0.8) for s in seeds]
        out["choices"][choice] = {
            "minutes": _spread(runs, "minutes"), "in_time": _spread(runs, "in_time"),
            "kept": sum(r["in_time"] >= PROMISE_IN_100 for r in runs),
            "tired_mornings_with_wrong_refund": sum(r["wrong_refunds_sent"] > 0 for r in tired),
            "gain_ends_at": gain_ends_at(choice)}
    return out
