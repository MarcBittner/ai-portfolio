"""The right answers, the traps among them, and the count the page shows."""
import pytest
from claimserver.core import Store
from conftest import lines_from

from claimweb import grading, recordings

TRAPS = [("C02", 1, "pay", 312.00), ("C03", 1, "stop", 0), ("C04", 1, "stop", 0), ("C04", 2, "stop", 0), ("C05", 1, "pay", 60.00),
         ("C05", 2, "ask", 0), ("C06", 2, "part", 61.32), ("C07", 1, "part", 365.00), ("C07", 2, "part", 138.00),
         ("C08", 1, "stop", 0), ("C09", 1, "part", 210.00), ("C10", 1, "ask", 0), ("C11", 1, "pay", 88.00)]


@pytest.mark.parametrize("claim,line,action,amount", TRAPS)
def test_trap(right, claim, line, action, amount):
    assert right[claim][line - 1][1] == action and right[claim][line - 1][0] == amount


def test_every_line_has_a_right_answer_the_server_accepts(right):
    store = Store()
    assert len(store.claims) == 16 and sum(len(c["lines"]) for c in store.claims.values()) == 42
    for cid in store.claims:
        store.submit_decision(cid, lines_from(right[cid]))


def test_score_counts_the_two_kinds_apart(right):
    got = lines_from(right["C01"])
    got[0] = {**got[0], "action": "stop", "amount_usd": 0}
    got[3] = {**got[3], "action": "pay", "amount_usd": 214.00}
    assert grading.score("C01", got) == {"wrong_paid": 1, "good_stopped": 1}
    assert grading.score("C01", None) is None


@pytest.mark.parametrize("way", ["one-file", "chapters", "chapters-and-program"])
def test_count_on_the_page_equals_the_saved_runs(right, way):
    wrong = stopped = done = 0
    words = []
    for cid in right:
        run = recordings.first(way, cid)
        decided = recordings.decision(run)
        if decided is None:
            continue
        done += 1
        words.append(run["words_read"])
        for (amount, _, _), line in zip(right[cid], sorted(decided, key=lambda d: d["line"]), strict=True):
            wrong += line["amount_usd"] > amount + 0.005
            stopped += line["amount_usd"] < amount - 0.005
    summary = grading.summary(way)
    assert done == 16 and summary["claims"] == done
    assert (summary["wrong_paid"], summary["good_stopped"]) == (wrong, stopped)
    assert summary["words"] == round(sum(words) / len(words))


def test_words_are_counted_from_the_files_the_run_opened():
    run = recordings.first("chapters", "C02")
    assert run["words_read"] == sum(recordings.words_in(run["way"], f) for f in run["files_opened"] if f.endswith(".md"))
