import pytest

from handover import engine
from handover.engine import Refused, act
from handover.model import Case, Doc
from handover.sample import DOCS


def go(case, *actions):
    for name, args in actions:
        case = act(case, name, args)
    return case


def read(fault="none", docs=DOCS):
    return act(engine.new("deal-1", docs, fault), "read", {})


DECIDED = [("pick", {"field": "seats", "value": 150}),
           ("promise", {"value": "import their old folders before go-live", "answer": "keep"}),
           ("pick", {"field": "billing", "value": "signed"})]


def approved(fault="none"):
    case = go(read(fault), *DECIDED)
    return act(case, "approve", {"name": "Priya", "code": engine.view(case)["code"]})


def run(case, times=1):
    for _ in range(times):
        case = act(case, "run", {})
    return case


def states(case):
    return {e.step: e.state for e in case.ledger}


def test_the_sample_opens_with_two_decisions():
    v = engine.view(read())
    assert [q["id"] for q in v["questions"]] == ["seats", "promise:import their old folders before go-live"]
    seats = v["questions"][0]
    assert [(o["value"], o["doc"]) for o in seats["options"]] == [(120, "order"), (150, "mail")] and seats["contract"] == 120
    assert v["steps"] == [] and v["stage"] == "decide"


def test_a_promise_that_the_order_form_includes_needs_no_decision():
    kept = engine.view(read())["promises"]
    assert [p["state"] for p in kept if "single sign-on" in p["value"]] == ["in the contract"]


def test_nothing_is_written_before_approval():
    case = go(read(), *DECIDED)
    with pytest.raises(Refused, match="approved"):
        run(case)
    with pytest.raises(Refused, match="decision"):
        act(read(), "approve", {"name": "P", "code": "x"})


def test_a_new_answer_ends_the_approval():
    case = act(approved(), "pick", {"field": "seats", "value": 120})
    assert case.approved == ""
    with pytest.raises(Refused, match="approved"):
        run(case)


def test_approval_is_for_the_values_that_were_on_the_screen():
    case = go(read(), *DECIDED)
    old = engine.view(case)["code"]
    case = act(case, "pick", {"field": "seats", "value": 120})
    with pytest.raises(Refused, match="changed since"):
        act(case, "approve", {"name": "Priya", "code": old})


def test_a_calm_run_writes_each_system_once():
    case = run(approved())
    s = case.systems
    assert engine.view(case)["stage"] == "done"
    assert (s.deal["seats"], s.deal_version) == (150, 2)
    assert [len(x) for x in (s.projects, s.subscriptions, s.drafts)] == [1, 1, 1]
    assert s.projects[0]["commitments"] == ["import their old folders before go-live", "set up single sign-on in week one"]
    assert (s.subscriptions[0]["seats"], s.subscriptions[0]["annual_value"]) == (120, 57600)


def test_more_seats_than_signed_is_a_question_about_money():
    # 57,600 for 120 seats is 480 a seat, so 150 seats at that price are 72,000
    case = go(read(), DECIDED[0], DECIDED[1])
    q = engine.view(case)["questions"]
    assert [x["id"] for x in q] == ["billing"] and "120" in q[0]["why"] and "72,000" in q[0]["options"][1]["label"]
    case = act(case, "pick", {"field": "billing", "value": "same_rate"})
    p = engine.payloads(case)["billing"]
    assert (p["seats"], p["annual_value"]) == (150, 72000)
    # another number of seats asks the question again
    assert [x["id"] for x in engine.view(act(case, "pick", {"field": "seats", "value": 140}))["questions"]] == ["billing"]
    assert engine.view(act(case, "pick", {"field": "seats", "value": 120}))["questions"] == []


def test_saved_but_timed_out_is_looked_up_and_not_sent_again():
    case = run(approved("saved_then_timeout"))
    assert engine.view(case)["stage"] == "check" and states(case) == {"crm": "done", "project": "unknown"}
    assert len(case.systems.projects) == 1
    case = run(case)
    assert engine.view(case)["stage"] == "done" and len(case.systems.projects) == 1
    assert case.plain["projects"] == 2
    assert "found" in next(e.note for e in case.ledger if e.step == "project")


def test_timed_out_before_saving_is_sent_again():
    case = run(approved("timeout_before_save"))
    assert case.systems.projects == []
    case = run(case)
    assert len(case.systems.projects) == 1 and case.plain["projects"] == 1
    assert next(e.tries for e in case.ledger if e.step == "project") == 2


def test_a_crash_after_billing_leaves_a_sent_entry_and_no_second_subscription():
    case = run(approved("crash_after_billing"))
    assert states(case)["billing"] == "sent" and len(case.systems.subscriptions) == 1
    case = run(Case(**case.model_dump(mode="json")))  # all that survives a crash is the stored case
    assert len(case.systems.subscriptions) == 1 and case.plain["subscriptions"] == 2
    assert engine.view(case)["stage"] == "done"


def test_a_colleagues_edit_is_not_overwritten_and_becomes_a_question():
    case = run(approved("colleague_edits_deal"))
    v = engine.view(case)
    assert v["stage"] == "decide" and case.approved == "" and case.systems.deal["seats"] == 135
    assert case.systems.projects == [] and v["questions"][0]["id"] == "seats"
    assert (135, "crm") in [(o["value"], o["doc"]) for o in v["questions"][0]["options"]]
    case = go(case, DECIDED[0], DECIDED[2])
    case = act(case, "approve", {"name": "Priya", "code": engine.view(case)["code"]})
    case = run(case)
    assert case.systems.deal["seats"] == 150 and engine.view(case)["stage"] == "done"


def test_after_writing_started_the_answers_are_closed():
    with pytest.raises(Refused, match="already"):
        act(run(approved("saved_then_timeout")), "pick", {"field": "seats", "value": 120})


def test_running_twice_changes_nothing():
    once = run(approved())
    with pytest.raises(Refused, match="done"):
        run(once)


def test_missing_facts_and_a_go_live_before_the_start_are_questions():
    docs = [Doc(id="a", name="a", text="Customer: Acme\nSeats: 10\nStart date: 1 March 2027\nWe go live on 1 February 2027.")]
    v = engine.view(read(docs=docs))
    q = {x["id"]: x["why"] for x in v["questions"]}
    assert set(q) == {"plan", "term_months", "annual_value", "contact", "go_live"} and "before the contract starts" in q["go_live"]


@pytest.mark.parametrize("field, value", [("seats", "many"), ("seats", 0), ("go_live", "tomorrow"), ("plan", " "), ("colour", "red"),
                                         ("go_live", "2027-01-01"), ("billing", "free")])
def test_a_typed_answer_must_fit(field, value):
    with pytest.raises(Refused):
        act(read(), "pick", {"field": field, "value": value})


def test_a_refused_promise_is_told_to_the_customer_and_not_planned():
    case = go(read(), DECIDED[0], DECIDED[2], ("promise", {"value": "import their old folders before go-live", "answer": "refuse"}))
    case = run(act(case, "approve", {"name": "Priya", "code": engine.view(case)["code"]}))
    assert case.systems.projects[0]["commitments"] == ["set up single sign-on in week one"]
    assert "not part of your contract: import your old folders" in case.systems.drafts[0]["body"]


def test_billing_and_crm_get_the_same_yearly_price():
    case = go(read(), DECIDED[0], DECIDED[1], ("pick", {"field": "billing", "value": "same_rate"}))
    p = engine.payloads(case)
    assert p["crm"]["annual_value"] == p["billing"]["annual_value"] == 72000


def test_the_email_speaks_to_the_customer():
    body = engine.payloads(go(read(), *DECIDED))["email"]["body"]
    assert "import your old folders" in body and "1 February 2027" in body and "their" not in body


def test_an_answer_can_be_taken_back_until_writing_starts():
    promise = "promise:import their old folders before go-live"
    case = act(approved(), "reopen", {"id": promise})
    assert case.approved == "" and [q["id"] for q in engine.view(case)["questions"]] == [promise]
    case = act(approved(), "reopen", {"id": "billing"})
    assert [q["id"] for q in engine.view(case)["questions"]] == ["billing"]
    with pytest.raises(Refused, match="already"):
        act(run(approved("saved_then_timeout")), "reopen", {"id": "billing"})
    with pytest.raises(Refused):
        act(approved(), "reopen", {"id": "nothing"})


def test_a_colleagues_edit_is_said_and_asked_even_over_a_typed_number():
    docs = [Doc(id="a", name="a", text="Customer: Acme\nPlan: Pro\nTerm: 12 months\nAnnual value: $900\nStart date: 1 March 2027\n"
                "Contact: Ann Lee\nWe go live on 1 April 2027.")]
    case = act(read("colleague_edits_deal", docs), "pick", {"field": "seats", "value": 200})
    case = run(act(case, "approve", {"name": "P", "code": engine.view(case)["code"]}))
    v = engine.view(case)
    assert v["changed"] and [q["id"] for q in v["questions"]] == ["seats"] and "colleague" in v["questions"][0]["why"]
    assert not engine.view(read())["changed"]


def test_a_covered_promise_names_what_the_order_form_includes():
    p = next(p for p in engine.view(read())["promises"] if "single" in p["value"])
    assert p["covers"] == "single sign-on"
