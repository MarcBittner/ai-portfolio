import json

import pytest

from asklaunch import desk as dk
from asklaunch.requests import COLUMNS, BadRequest, read_csv

NEW = {"id": "N-1", "requested_on": "2026-12-08", "customer": "Somebody New", "plan": "team", "customer_months": 20,
       "unpaid_invoices": 0, "order_id": "SO-1", "item": "software", "ordered_on": "2026-12-01",
       "delivered_on": "2026-12-03", "amount": 40}


class Run:
    def __init__(self):
        self.desk, self.events = dk.new_desk(), []

    def do(self, kind, **more):
        event = dk.prepare(self.desk, {"kind": kind} | more)
        self.desk = dk.apply(self.desk, event)
        self.events.append(json.loads(json.dumps(event)))
        return dk.view(self.desk)


@pytest.fixture
def run():
    return Run()


def ready(run):
    """Everything past decisions can answer, and the rule nobody wrote down."""
    rule = run.do("take_past")["odd"]["rule"]
    run.do("add_rule", **{k: rule[k] for k in ("field", "value", "outcome")})
    return run.do("take_past")


def test_the_sample_tells_its_story(run):
    v = dk.view(run.desk)
    assert (v["total"], v["hand"], len(v["questions"]), v["from_past"]["count"]) == (120, 109, 14, 10)
    v = run.do("take_past")
    assert (v["hand"], [q["title"] for q in v["questions"]]) == (30, ['What does "Large" mean?',
                                                                    'What does "old" mean?'])
    assert v["questions"][0]["best"] and v["from_past"]["count"] == 0  # 22 of 25 is below 90%
    assert (v["odd"]["rule"]["value"], v["odd"]["rule"]["hits"], v["odd"]["rule"]["of"]) == ("gift card", 6, 6)
    v = run.do("add_rule", field="item", value="gift card", outcome="manager")
    assert v["from_past"]["count"] == 1  # without the gift cards in the way, "Large" is clear
    v = run.do("take_past")
    assert (v["hand"], len(v["questions"]), v["agree"], v["compared"]) == (5, 1, 114, 115)
    assert "1 answer from you" in v["message"] and "delivered more than 90 days ago" in v["message"]


def test_launch_holds_what_is_open_and_an_answer_releases_it(run):
    ready(run)
    run.do("launch")
    v = run.do("next_week")
    held = {x["row"]["id"]: x for x in v["live"] if not x["who"]}
    assert set(held) == {"CR-1127", "CR-1128"}
    assert set(held["CR-1127"]["possible"]) == {"account_manager", "refuse"}
    # This pair of sentences changed no past request. The first new one that meets both brings the question up.
    assert next(q for q in v["questions"] if q["id"] == "order:r4:r5")["past"] == []
    decided = {x["row"]["id"]: x["outcome"] for x in v["live"] if x["who"]}
    run.do("answer", question="order:r4:r5", option="r5")
    run.do("answer", question="c6", option="days_since_delivery>90")
    v = run.do("launch")
    assert v["versions"][-1]["released"] == ["CR-1127", "CR-1128"] and v["versions"][-1]["differ"] == []
    after = {x["row"]["id"]: x["outcome"] for x in v["live"]}
    assert after | decided == after
    assert (after["CR-1127"], after["CR-1128"]) == ("refuse", "manager")


def test_a_changed_answer_names_what_it_would_have_decided_differently(run):
    ready(run)
    run.do("launch")
    run.do("request", row=NEW | {"amount": 80})
    run.do("answer", question="c1", option="amount<=50")
    v = run.do("launch")
    assert v["versions"][-1]["differ"] == ["N-1"]
    assert (v["live"][0]["outcome"], v["live"][0]["version"], v["live"][0]["would_now"]) == ("approve", 1, ["review"])


def test_the_same_request_twice_is_one_decision(run):
    with pytest.raises(dk.Conflict, match="Nothing is launched"):
        run.do("request", row=NEW)
    ready(run)
    run.do("launch")
    run.do("request", row=NEW)
    assert len(run.do("request", row=NEW)["live"]) == 1
    with pytest.raises(dk.Conflict, match="other details"):
        run.do("request", row=NEW | {"amount": 41})
    with pytest.raises(dk.Conflict, match="past request"):
        run.do("request", row=NEW | {"id": "cr-1001"})


def test_a_person_can_decide_a_held_request_once(run):
    run.do("launch")
    assert run.do("request", row=NEW | {"amount": 80})["live"][0]["who"] is None
    assert run.do("decide", id="N-1", outcome="approve")["live"][0]["who"] == "person"
    with pytest.raises(dk.Conflict):
        run.do("decide", id="N-1", outcome="refuse")
    run.do("answer", question="c1", option="amount<=50")
    assert run.do("launch")["live"][0]["outcome"] == "approve"


def test_kept_events_rebuild_the_same_desk(run):
    ready(run)
    run.do("option", question="c6", value=45)
    run.do("launch")
    run.do("next_week")
    run.do("decide", id="CR-1127", outcome="refuse")
    run.do("ask", text="Small credits go through.\nEverything else needs a manager.")
    run.do("launch")
    assert dk.view(dk.replay(run.events)) == dk.view(run.desk)


def test_damaged_kept_events_are_refused():
    spec = dk.sample_reading()
    spec["rules"][0]["quote"] = "Pay everybody"
    for event in ({"kind": "ask", "text": dk.SAMPLE_ASK, "spec": spec}, {"kind": "ask", "text": "x", "spec": None},
                  {"kind": "nothing"}, {"kind": "answer", "question": "order:r1:r9", "option": "r1"},
                  {"kind": "answer", "question": ["c1"], "option": "r1"}, {"kind": "take_past", "answers": [["c1"]]}):
        with pytest.raises(BadRequest):
            dk.apply(dk.new_desk(), event)


def test_reopen_own_number_and_remove(run):
    ready(run)
    assert run.do("answer", question="rest", option=None)["hand"] > 5
    v = run.do("option", question="c1", value="75")
    run.do("answer", question="c1", option="amount<=75")
    with pytest.raises(dk.Conflict, match="already there"):
        run.do("option", question="c1", value=75)
    v = run.do("remove_rule", rule="x-item-gift_card")
    assert not any(s["added"] for s in v["sentences"])


def test_own_past_requests(run):
    head = ",".join(c for c in COLUMNS if c != "decided")
    line = "A-1,2026-12-01,Ada Foods,team,9,0,SO-1,software,2026-11-01,2026-11-04,"
    v = run.do("past", csv=f"{head}\n{line}$20\n{line.replace('A-1', 'A-2').replace('12-01', '12-03', 1)}30\n")
    assert v["total"] == 2 and not v["next_week"]
    assert (v["rows"][1]["days_since_last_credit"], v["rows"][1]["earlier_on_order"]) == (2, 1)
    for text, why in ((f"{head}\n{line}x", 'Line 2: amount: "x"'), (head, "no request"), ("a,b\n1,2", "Missing"),
                      (f"{head}\n{line}1\n{line}2", "twice"), (f"{head}\n{line}1,2,3", "more values"),
                      (f"{head}\n{line}nan", "amount"), (f"{head}\n{line.replace('2026-11-04', '2026-10-04')}5", "dates")):
        with pytest.raises(BadRequest, match=why):
            read_csv(text)


def test_the_same_word_with_another_capital_is_one_question(run):
    v = run.do("ask", text="Small credits go through. For old orders, small credits need a manager.")
    assert [[w["word"] for w in s["words"]] for s in v["sentences"]] == [["Small"], ["old", "Small"]]


def test_a_decision_by_hand_that_the_new_version_contradicts_is_listed_too(run):
    run.do("launch")
    run.do("request", row=NEW | {"amount": 80})
    run.do("decide", id="N-1", outcome="approve")
    run.do("answer", question="rest", option="review")
    run.do("answer", question="c1", option="amount<=50")
    v = run.do("launch")
    assert v["versions"][-1]["differ"] == ["N-1"] and v["live"][0]["outcome"] == "approve"


def test_a_new_ask_does_not_count_as_an_answer_to_the_old_question(run):
    run.do("launch")
    run.do("request", row=NEW | {"amount": 80})
    v = run.do("ask", text="Hardware requests need a manager. Large credits need a manager.")
    assert [q["settled"] for q in v["live"][0]["questions"]] == [False, False]
    v = run.do("ask", text="Software requests need a manager.")
    assert [q["settled"] for q in v["live"][0]["questions"]] == [True, True]
