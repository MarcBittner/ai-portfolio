"""The rule of the app: a request is decided only when every reading still open gives the same result."""
import itertools
import random

import pytest

from asklaunch.engine import OUTCOMES, Contradiction, Draft, Reading, assess, settled_by_past, unwritten


def row(id, amount, plan="team", decided="", **more):
    base = {"id": id, "amount": amount, "plan": plan, "item": "software", "customer_months": 24, "unpaid_invoices": 0,
            "days_since_order": 10, "days_since_delivery": 5, "days_since_last_credit": None, "earlier_on_order": 0}
    return base | {"decided": decided} | more


def option(key, *tests):
    return {"key": key, "tests": [list(t) for t in tests]}


def hand_draft():
    """Small goes through, over $500 needs a manager, enterprise goes to the account manager."""
    return Draft(
        rules=[{"id": "r1", "quote": "Small ones go through", "outcome": "approve", "when": ["small"]},
               {"id": "r2", "quote": "Over $500 needs a manager", "outcome": "manager", "when": ["over500"]},
               {"id": "r3", "quote": "Enterprise goes to the account manager", "outcome": "account_manager",
                "when": ["enterprise"]}],
        conditions={"small": {"word": "Small", "options": [option("50", ("amount", "<=", 50)),
                                                            option("100", ("amount", "<=", 100))]},
                    "over500": {"word": "Over $500", "options": [option("500", ("amount", ">", 500))]},
                    "enterprise": {"word": "Enterprise", "options": [option("e", ("plan", "==", "enterprise"))]}})


A, B, C = row("a", 40), row("b", 80), row("c", 40, "enterprise")
D, E, F = row("d", 600), row("e", 600, "enterprise"), row("f", 300)
ROWS = [A, B, C, D, E, F]


def test_worked_by_hand():
    r = Reading(hand_draft())
    assert r.possible(A) == {"approve"}
    assert r.possible(D) == {"manager"}
    assert r.possible(C) == {"approve", "account_manager"}
    assert r.possible(E) == {"manager", "account_manager"}
    assert r.possible(B) == r.possible(F) == set(OUTCOMES)
    assert r.matters(A) == r.matters(D) == set()
    assert r.matters(B) == {"small", "rest"}
    assert r.matters(C) == {"order:r1:r3"}
    assert r.matters(E) == {"order:r2:r3"}
    assert r.matters(F) == {"rest"}


def test_what_each_answer_would_leave_open():
    found = {q["id"]: q for q in assess(hand_draft(), ROWS)["questions"]}
    left = {q: {o["key"]: o["left"] for o in found[q]["options"]} for q in found}
    assert left["small"] == {"50": 4, "100": 3}  # at $50 request b still falls through to "no sentence applies"
    assert left["rest"]["review"] == 3  # f is settled; b is review or approve
    assert left["rest"]["approve"] == 2  # b is now approved under both meanings of small
    assert left["order:r1:r3"] == {"r1": 3, "r3": 3}
    assert "order:r1:r2" not in found  # small and over $500 never meet


def test_an_order_that_follows_from_two_answers_is_not_asked():
    d = hand_draft()
    d.order = {("r3", "r1"), ("r1", "r2")}
    assert Reading(d).possible(E) == {"account_manager"}
    with pytest.raises(Contradiction):
        d.with_order("r2", "r3")


def test_people_did_it_this_way():
    rows = [A | {"decided": "approve"}, B | {"decided": "approve"}, C | {"decided": "account_manager"}]
    found = {q["id"]: q for q in assess(hand_draft(), rows)["questions"]}
    assert {o["key"]: o["fits"] for o in found["order:r1:r3"]["options"]} == {"r1": 0, "r3": 1}
    assert found["order:r1:r3"]["of"] == 1


def test_past_decisions_answer_a_question_only_when_one_answer_clearly_fits():
    rows = [row(f"e{i}", 40, "enterprise", decided="account_manager") for i in range(9)]
    rows += [row(f"m{i}", 80, decided="approve") for i in range(3)]
    answers, left = settled_by_past(hand_draft(), rows)
    assert ("order:r1:r3", "r3") in answers
    assert not {q for q, _ in answers} & {"small", "rest"}  # $80 was approved: as "small", or as "no sentence applies"
    assert {q["id"] for q in left["questions"]} == {"small", "rest"}
    for r in rows[:2]:
        r["decided"] = "approve"  # 7 of 9 is below 90%
    assert settled_by_past(hand_draft(), rows)[0] == []


def test_a_rule_nobody_wrote_down_is_found_by_what_the_requests_share():
    gifts = [row(f"g{i}", 20, item="gift card", decided="review") for i in range(3)]
    others = [row(f"o{i}", 20, decided="approve") for i in range(3)]
    found = unwritten(hand_draft(), gifts + others)
    assert (found["rule"]["field"], found["rule"]["value"], found["rule"]["outcome"]) == ("item", "gift card", "review")
    assert found["rule"]["hits"] == 3 and found["rule"]["of"] == 3
    gifts[0]["decided"] = gifts[1]["decided"] = "approve"
    found = unwritten(hand_draft(), gifts + others)
    assert found["rows"] == ["g2"] and found["rule"] is None


# ---- the fast engine against plain enumeration of every reading ----

def random_draft(rng):
    fields = [("amount", "<=", [1, 2, 3]), ("amount", ">", [1, 2, 3]), ("customer_months", ">=", [1, 2]),
              ("unpaid_invoices", "==", [0, 1])]
    conditions = {}
    for i in range(rng.randint(2, 4)):
        f, op, values = rng.choice(fields)
        chosen = rng.sample(values, rng.randint(1, len(values)))
        conditions[f"c{i}"] = {"word": f"w{i}", "options": [option(str(v), (f, op, v)) for v in chosen]}
    rules = [{"id": f"r{i}", "quote": "", "outcome": rng.choice(list(OUTCOMES)),
              "when": rng.sample(list(conditions), rng.randint(1, 2))} for i in range(rng.randint(1, 4))]
    d = Draft(rules=rules, conditions=conditions, rest=rng.choice([None, None, "review"]))
    for c in conditions:
        if rng.random() < 0.3:
            d.answers[c] = rng.choice(conditions[c]["options"])["key"]
    for a, b in itertools.combinations([r["id"] for r in rules], 2):
        if rng.random() < 0.3:
            try:
                d = d.with_order(*rng.sample([a, b], 2))
            except Contradiction:
                pass
    return d


OPS = {"<=": lambda a, b: a <= b, ">": lambda a, b: a > b, ">=": lambda a, b: a >= b, "==": lambda a, b: a == b}


def plain_results(d, r):
    """{(chosen options, order of the sentences, result when none applies): result} by brute force."""
    names = list(d.conditions)
    options = [[o for o in d.conditions[c]["options"] if d.answers.get(c, o["key"]) == o["key"]] for c in names]
    orders = [p for p in itertools.permutations(x["id"] for x in d.rules)
              if all(p.index(a) < p.index(b) for a, b in d.order)]
    rules = {x["id"]: x for x in d.rules}
    out = {}
    for chosen in itertools.product(*options):
        true = {c: all(OPS[op](r[f], v) for f, op, v in o["tests"]) for c, o in zip(names, chosen)}
        for p in orders:
            for rest in [d.rest] if d.rest else OUTCOMES:
                hit = next((x for x in p if all(true[c] for c in rules[x]["when"])), None)
                out[tuple(o["key"] for o in chosen), p, rest] = rules[hit]["outcome"] if hit else rest
    return names, out


def plain_matters(d, names, out):
    found = set()
    for (chosen, p, rest), result in out.items():
        for i, c in enumerate(names):
            for o in d.conditions[c]["options"]:
                other = out.get((chosen[:i] + (o["key"],) + chosen[i + 1:], p, rest))
                if other and other != result:
                    found.add(c)
        for i in range(len(p) - 1):
            swapped = p[:i] + (p[i + 1], p[i]) + p[i + 2:]
            if out.get((chosen, swapped, rest), result) != result:
                found.add("order:" + ":".join(sorted(p[i:i + 2])))
        if not d.rest and any(out[chosen, p, x] != result for x in OUTCOMES):
            found.add("rest")
    return found


@pytest.mark.parametrize("seed", range(250))
def test_same_as_trying_every_reading(seed):
    rng = random.Random(seed)
    d = random_draft(rng)
    for _ in range(6):
        r = row("x", rng.randint(0, 4), customer_months=rng.randint(0, 3), unpaid_invoices=rng.randint(0, 1))
        names, out = plain_results(d, r)
        assert Reading(d).possible(r) == set(out.values())
        assert Reading(d).matters(r) == plain_matters(d, names, out)


@pytest.mark.parametrize("seed", range(100))
def test_an_answer_never_changes_what_was_already_decided(seed):
    rng = random.Random(seed)
    d = random_draft(rng)
    rows = [row(str(i), rng.randint(0, 4), customer_months=rng.randint(0, 3), unpaid_invoices=rng.randint(0, 1))
            for i in range(12)]
    before = [Reading(d).possible(r) for r in rows]
    for q in assess(d, rows)["questions"]:
        for o in q["options"]:
            after = Reading(d.with_answer(q["id"], o["key"]))
            assert all(after.possible(r) <= b for r, b in zip(rows, before))
