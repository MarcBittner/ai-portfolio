import random
import re

import pytest

from rulecheck import report
from rulecheck.agreement import alpha, exact_p
from rulecheck.data import make_labels
from rulecheck.model import majority
from rulecheck.rules import analyse

TRAIN = make_labels.read_messages("messages_train.txt")
TEST = make_labels.read_messages("messages_test.txt")
TODAY = make_labels.label_all(TRAIN, (1, 2, 3), "today")


def units(labels=TODAY, relabel=lambda rule: rule):
    return [[(who, lab, relabel(rule)) for who, (lab, rule) in zip((1, 2, 3), row)]
            for row in labels.values()]


def column(text):
    return [None if x == "*" else x for x in text.split()]


def test_alpha_matches_the_published_worked_example():
    a = column("* * * * * 3 4 1 2 1 1 3 3 * 3")
    b = column("1 * 2 1 3 3 4 3 * * * * * * *")
    c = column("* * 2 1 3 4 4 * 2 1 1 3 3 * 4")
    assert round(alpha(list(zip(a, b, c))), 3) == 0.691


def test_all_alike_gives_one_and_a_gap_is_no_disagreement():
    assert alpha([["M", "M", "M"], ["R", "R", "R"]]) == 1
    assert alpha([["M", "M", "M"]] * 3) == 1
    assert alpha([["M", "M", None], ["R", None, "R"], [None, None, "C"]]) == 1


@pytest.mark.parametrize("right_now, wrong_now, p", [
    (5, 0, 0.0625),                      # 2 * 1/32
    (5, 1, 0.21875),                     # 2 * (1+6)/64
    (14, 3, 1668 / 131072),              # 2 * (1+17+136+680)/131072
])
def test_exact_test_against_sums_worked_out_by_hand(right_now, wrong_now, p):
    assert exact_p(right_now, wrong_now) == pytest.approx(p)


def test_exact_test_with_nothing_changed():
    assert exact_p(0, 0) == 1


def test_rule_four_is_found_and_rule_six_is_a_person():
    found = analyse(units())
    assert found["weak"] == 4
    assert found["persons"] == [{"rule": 6, "labeler": 2}]


def test_finding_does_not_depend_on_rule_numbers_or_message_order():
    new = {1: 5, 2: 3, 3: 6, 4: 1, 5: 2, 6: 4}
    rows = units(relabel=new.get)
    random.Random(1).shuffle(rows)
    found = analyse(rows)
    assert found["weak"] == new[4]
    assert found["persons"] == [{"rule": new[6], "labeler": 2}]


def test_one_careless_labeler_blames_no_rule():
    dice = random.Random(7)
    rows = []
    for _ in range(480):
        rule = dice.choice([1, 2, 3, 5, 6])
        row = [(who, f"L{rule}", rule) for who in (1, 2, 3)]
        if dice.random() < 0.3:
            row[2] = (3, f"L{dice.choice([x for x in (1, 2, 3, 5, 6) if x != rule])}", rule)
        rows.append(row)
    assert analyse(rows)["weak"] is None


def test_no_model_trains_on_the_owners_messages():
    words = lambda t: set(re.findall(r"[a-z']+", t.lower()))  # noqa: E731
    assert (len(TRAIN), len(TEST)) == (480, 160)
    for source in report.SOURCES:
        assert sum(m["source"] == source for m in TRAIN) == 120
        assert sum(m["source"] == source for m in TEST) == 40
    train = [words(m["text"]) for m in TRAIN]
    for m in TEST:
        a = words(m["text"])
        assert max(len(a & b) / len(a | b) for b in train) < 0.46, m["text"]
    for wording in report.WORDINGS:
        used = {row["text"] for row in report.training_rows(wording)}
        assert not used & {m["text"] for m in TEST}


def test_majority():
    assert majority(["M", "R", "M"]) == "M"
    assert majority(["M", "R", "C"]) is None


def test_a_batch_on_exactly_the_limit_is_delivered():
    assert report.decide(0.80) == "Deliver"
    assert report.decide(0.7999) == "Hold"


def test_held_batch_is_not_in_the_labels_file():
    result = report.build("today")
    held = {b["source"] for b in result["batches"] if b["state"] == "Hold"}
    assert held
    sources = {row["source"] for row in report.labels_rows("today")}
    assert sources and not held & sources


def test_same_press_same_answer():
    assert report.build.__wrapped__("b") == report.build.__wrapped__("b")


def test_the_price_of_a_change_is_counted_from_the_run():
    uses_rule_4 = sum(any(rule == 4 for _, rule in row) for row in TODAY.values())
    again = report.build("b")["relabel"]
    assert again["messages"] == uses_rule_4
    assert again["labels"] == 3 * (uses_rule_4 + 40)
    assert again["all_labels"] == 1440
