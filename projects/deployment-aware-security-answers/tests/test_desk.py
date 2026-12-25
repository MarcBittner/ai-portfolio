import pytest

from answerdesk.desk import Desk, Refused


@pytest.fixture
def desk():
    return Desk()


def states(desk, cid="harrow"):
    return {q["topic"]: q["state"] for q in desk.view(cid)["customer"]["questions"]}


def request(desk, topic, cid="harrow"):
    return next(r for r in desk.view(cid)["queue"] if r["topic"] == topic and r["customer_id"] == cid)


def to_on_premises(desk):
    desk.fix("harrow")
    desk.send("harrow")
    desk.set_rule("harrow", "no_outbound", True)
    desk.move("harrow", "onprem")


def test_standard_drafts_are_untrue_for_customer_cloud(desk):
    s = list(states(desk).values())
    assert (s.count("untrue"), s.count("out_of_date"), s.count("ready")) == (7, 1, 4)


def test_the_same_drafts_are_true_for_the_vendor_run_service(desk):
    assert set(states(desk, "dunmore").values()) == {"ready", "waiting"}


def test_untrue_drafts_cannot_be_sent(desk):
    with pytest.raises(Refused, match="8 drafts"):
        desk.send("harrow")
    assert desk.view("harrow")["customer"]["letters"] == []


def test_fix_uses_an_approved_answer_or_asks_the_owner_and_never_writes_one(desk):
    desk.fix("harrow")
    s = states(desk)
    assert {t for t, v in s.items() if v == "waiting"} == {"soc2", "backup", "pentest"}
    assert list(s.values()).count("ready") == 9
    assert request(desk, "soc2")["team"] == "Compliance"


def test_fix_one_question_only(desk):
    desk.fix("harrow", "keys")
    s = states(desk)
    assert s["keys"] == "ready" and s["access"] == "untrue"


def test_putting_a_late_request_first_is_refused_when_another_customer_pays_for_it(desk):
    desk.fix("harrow")
    late = request(desk, "backup")
    assert late["late"] and late["finish"] == "Fri 5 Mar"
    with pytest.raises(Refused, match="Dunmore Rail"):
        desk.put_first(late["id"])
    desk.escalate(late["id"])
    assert not request(desk, "backup")["late"]
    assert not request(desk, "diagram", "dunmore")["late"]


def test_putting_first_works_when_nobody_else_becomes_late(desk):
    desk.fix("harrow", "soc2")
    r = request(desk, "soc2")
    assert r["finish"] == "Tue 2 Mar"
    desk.put_first(r["id"])
    assert request(desk, "soc2")["finish"] == "Mon 1 Mar"
    assert not request(desk, "soc2", "corvane")["late"]


def test_only_late_work_can_be_escalated(desk):
    desk.fix("harrow")
    with pytest.raises(Refused, match="on time"):
        desk.escalate(request(desk, "soc2")["id"])


def test_a_team_takes_one_escalation_at_a_time(desk):
    desk.fix("harrow")
    desk.escalate(request(desk, "backup")["id"])
    desk.send("harrow")
    desk.fix("pellworth", "backup")
    desk.next_day()
    desk.next_day()
    desk.set_rule("harrow", "no_outbound", True)
    desk.move("harrow", "onprem")
    desk.correct("harrow")
    late = request(desk, "outbound")
    assert late["late"]
    with pytest.raises(Refused, match="already has one"):
        desk.escalate(late["id"])
    desk.put_first(late["id"])
    assert not request(desk, "outbound")["late"]


def test_reply_holds_only_true_answers_dates_the_rest_and_takes_back_the_promise(desk):
    desk.fix("harrow")
    desk.send("harrow")
    letter = desk.view("harrow")["customer"]["letters"][0]
    assert len(letter["answers"]) == 9
    assert {f["topic"]: f["date"] for f in letter["follow"]}["Backup and recovery"] == "Mon 8 Mar"
    assert len(letter["promises"]) == 1 and "12 Feb" in letter["promises"][0]
    assert "with no work for you" in letter["promises"][0]


def test_a_new_rule_fails_the_deployment_and_stops_sending(desk):
    desk.fix("harrow")
    desk.set_rule("harrow", "no_outbound", True)
    fit = {f["model"]: f["fails"] for f in desk.view("harrow")["customer"]["fit"]}
    assert fit["cloud"] and fit["saas"] and fit["airgap"] and not fit["onprem"]
    with pytest.raises(Refused, match="Customer cloud"):
        desk.send("harrow")
    with pytest.raises(Refused, match="Air-gapped"):
        desk.move("harrow", "airgap")


def test_moving_finds_the_sent_answers_that_became_untrue(desk):
    to_on_premises(desk)
    assert {t for t, v in states(desk).items() if v == "recall"} == {"patching", "prompts", "outbound"}
    with pytest.raises(Refused, match="already sent"):
        desk.send("harrow")


def test_moving_restarts_only_the_requests_whose_answer_changes(desk):
    desk.fix("harrow")
    desk.next_day()
    before = request(desk, "backup")
    assert before["left"] == 3
    desk.escalate(before["id"])
    desk.next_day()
    assert request(desk, "backup")["left"] == 2
    desk.set_rule("harrow", "no_outbound", True)
    desk.move("harrow", "onprem")
    assert request(desk, "backup")["left"] == 3
    assert request(desk, "backup")["model"] == "On-premises"


def test_corrections_replace_or_withdraw_every_untrue_answer(desk):
    to_on_premises(desk)
    desk.correct("harrow")
    letter = desk.view("harrow")["customer"]["letters"][0]
    assert letter["kind"] == "Correction"
    assert {a["topic"] for a in letter["answers"]} == {"Patching", "Model hosting"}
    assert [w["topic"] for w in letter["withdrawn"]] == ["Outbound connections"]
    s = states(desk)
    assert "recall" not in s.values() and s["outbound"] == "waiting" and s["keys"] == "sent"


def test_a_finished_answer_joins_the_library_and_serves_the_next_customer(desk):
    desk.fix("harrow", "pentest")
    assert not question(desk, "pellworth", "pentest")["replacement"]
    desk.next_day()
    assert states(desk)["pentest"] == "ready"
    assert question(desk, "pellworth", "pentest")["replacement"]
    desk.fix("pellworth", "pentest")
    assert states(desk, "pellworth")["pentest"] == "ready"


def question(desk, cid, topic):
    return next(q for q in desk.view(cid)["customer"]["questions"] if q["topic"] == topic)


def test_one_finished_answer_closes_every_request_it_is_true_for(desk):
    to_on_premises(desk)
    assert request(desk, "soc2", "corvane")
    desk.next_day()
    assert states(desk)["soc2"] == states(desk, "corvane")["soc2"] == "ready"


def test_a_promise_no_deployment_can_keep_is_shown(desk):
    q = question(desk, "lakemont", "fedramp")
    assert q["state"] == "ready" and q["promise"]["broken"]


def test_correcting_without_anything_to_correct_is_refused(desk):
    with pytest.raises(Refused):
        desk.correct("harrow")


def test_the_whole_review_can_be_finished_in_time(desk):
    desk.fix("harrow")
    desk.escalate(request(desk, "backup")["id"])
    desk.send("harrow")
    desk.set_rule("harrow", "no_outbound", True)
    desk.move("harrow", "onprem")
    desk.correct("harrow")
    for _ in range(3):
        desk.next_day()
    desk.send("harrow")
    assert set(states(desk).values()) == {"sent"}
    assert desk.view("harrow")["today"] == "Thu 4 Mar"


def test_customers_who_wait_for_the_same_answer_get_the_same_date(desk):
    to_on_premises(desk)
    assert request(desk, "soc2")["finish"] == request(desk, "soc2", "corvane")["finish"] == "Mon 1 Mar"


def test_every_date_shown_is_the_day_the_answer_comes(desk):
    to_on_premises(desk)
    desk.correct("harrow")
    desk.fix("pellworth")
    desk.fix("corvane")
    desk.fix("lakemont")
    due = {r["id"]: r["finish"] for r in desk.view("harrow")["queue"]}
    done = {}
    while desk.queue:
        today, before = desk.view("harrow")["today"], {r["id"] for r in desk.queue}
        desk.next_day()
        done |= dict.fromkeys(before - {r["id"] for r in desk.queue}, today)
    assert done == due


def test_a_promise_is_taken_back_only_by_a_letter_that_says_so(desk):
    for rule in ("own_keys", "own_place"):
        desk.set_rule("harrow", rule, False)
    desk.move("harrow", "saas")
    desk.fix("harrow")
    desk.send("harrow")
    assert desk.view("harrow")["customer"]["letters"][0]["promises"] == []
    desk.move("harrow", "cloud")
    desk.correct("harrow")
    assert "12 Feb" in desk.view("harrow")["customer"]["letters"][0]["promises"][0]


def test_putting_first_says_when_it_does_not_help(desk):
    desk.fix("harrow", "backup")
    desk.next_day()
    desk.next_day()
    assert "still late" in desk.put_first(request(desk, "backup")["id"])
