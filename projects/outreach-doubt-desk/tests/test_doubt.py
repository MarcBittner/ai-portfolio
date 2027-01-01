"""The hard rule: a doubt is asked about only when its answer would change what leaves the building."""

from desk import desk, message, person, plan, ticket, usage

from doubtdesk.rules import MAX_DOUBTS, view


def one(ws, mid="M-1"):
    return next(m for m in view(ws)["messages"] if m["id"] == mid)


def same(ws, q, yes):
    return {**ws, "answers": [*ws["answers"], {"a": q["a"], "b": q["b"], "same": yes}]}


TWIN = {"company": "Alder Foods Group", "domain": "alderfoods.example"}


def test_a_shared_domain_or_subdomain_joins_without_a_question():
    ws = desk(people=[person()], billing=[plan("Other Name", "eu.alder.example")], messages=[message()])
    assert one(ws)["rule"] == "fit"
    assert view(ws)["doubts"] == {"found": 0, "matter": 0}


def test_two_companies_under_one_country_ending_stay_apart():
    ws = desk(people=[person(domain="alder.co.uk")], billing=[plan("Birch Labs", "birch.co.uk")],
              messages=[message(domain="alder.co.uk")])
    assert one(ws)["status"] == "send"


def test_a_shared_mail_provider_joins_nothing():
    ws = desk(people=[person("Alder Foods", "gmail.com")], billing=[plan("Birch Labs", "gmail.com")],
              messages=[message(domain="alder.example", email="ana@gmail.com")])
    assert one(ws)["question"]["kind"] == "match"  # Alder's own person, known by name only


def test_a_similar_name_is_asked_when_it_decides():
    ws = desk(people=[person()], billing=[plan(**TWIN)], messages=[message()])
    m = one(ws)
    assert m["status"] == "ask"
    q = m["question"]
    assert (q["if_yes"]["status"], q["if_no"]["status"]) == ("no", "send")
    assert one(same(ws, q, True))["rule"] == "fit"
    assert one(same(ws, q, False))["status"] == "send"


def test_a_similar_name_is_not_asked_when_nothing_changes():
    twin = {"id": "C-9", "name": "Alder Foods Group", "domain": "alderfoods.example"}
    ws = desk(people=[person()], crm=[twin], messages=[message()])
    assert one(ws)["status"] == "send"
    assert view(ws)["doubts"] == {"found": 1, "matter": 0}


def test_a_stopped_message_asks_nothing():
    ws = desk(people=[person(status="unsubscribed")], billing=[plan(**TWIN)], messages=[message()])
    assert one(ws)["status"] == "no"
    assert view(ws)["doubts"] == {"found": 1, "matter": 0}


def test_numbers_from_a_doubtful_record_are_a_doubt_too():
    # 41 of 50 TB goes either way, but with the twin it would read 43 of 50 TB.
    ws = desk(people=[person()], billing=[plan()], product=[usage(41), usage(2, id="W-2", **TWIN)],
              messages=[message("expand")])
    assert one(ws)["status"] == "ask"


def test_a_pasted_id_that_nothing_else_supports_is_a_doubt():
    crm = {"id": "C-1", "name": "Alder Foods", "domain": "alder.example"}
    ws = desk(people=[person()], crm=[crm], billing=[plan("Birch Labs", "birch.example", crm_id="C-1")],
              messages=[message()])
    assert one(ws)["status"] == "ask"
    agreed = desk(people=[person()], crm=[crm], billing=[plan("Alder Foods Ltd", "alder-pay.example", crm_id="C-1")],
                  messages=[message()])
    assert one(agreed)["rule"] == "fit"


def test_an_answer_for_one_record_covers_its_whole_group():
    ws = desk(people=[person()], billing=[plan(**TWIN)], product=[usage(3, **TWIN)], messages=[message()])
    done = same(ws, one(ws)["question"], False)
    assert view(done)["doubts"]["found"] == 0


def test_a_late_support_feed_holds_customers_only():
    ws = desk(late=["support"], people=[person(), person("Birch Labs", "birch.example")],
              billing=[plan()], product=[usage(45)],
              messages=[message("expand"), message("intro", "Birch Labs", "birch.example", id="M-2")])
    assert one(ws)["status"] == "feed"
    assert one(ws)["question"]["feed"] == "support"
    assert one(ws, "M-2")["status"] == "send"


def test_a_late_support_feed_does_not_matter_when_a_rep_takes_it():
    crm = {"id": "C-1", "name": "Alder Foods", "domain": "alder.example", "owner": "Jo Hart",
           "deal_stage": "Proposal", "deal_activity": "2027-01-10"}
    ws = desk(late=["support"], people=[person()], billing=[plan()], product=[usage(45)], crm=[crm],
              messages=[message("expand")])
    assert one(ws)["status"] == "rep"


def test_each_late_feed_holds_what_it_could_spoil():
    rows = {"people": [person()], "billing": [plan(renews="2027-02-01")], "messages": [message("renew")]}
    assert one(desk(late=["people"], **rows))["question"]["feed"] == "people"
    assert one(desk(late=["billing"], **rows))["question"]["feed"] == "billing"
    assert one(desk(late=["crm"], **rows))["question"]["feed"] == "crm"
    assert one(desk(late=["product"], **rows))["status"] == "send"


def test_two_doubts_name_the_feed_first_then_the_match():
    ws = desk(late=["support"], people=[person(**TWIN)], billing=[plan()], product=[usage(45, **TWIN)],
              messages=[message("expand", **TWIN)])
    m = one(ws)
    assert (m["status"], m["open_questions"]) == ("feed", 2)
    ws["feeds"]["support"]["synced"] = ws["now"]
    assert one(ws)["status"] == "ask"


def test_a_ticket_at_a_doubtful_twin_is_asked():
    ws = desk(people=[person()], billing=[plan()], product=[usage(45)], support=[ticket(**TWIN)],
              messages=[message("expand")])
    assert one(ws)["status"] == "ask"


def test_too_many_doubts_never_send():
    places = ["Bergen", "Lucknow", "Quito", "Zhytomyr", "Oslo", "Perth", "Fukuoka", "Nantes", "Ivalo"]
    crm = [{"id": f"C-{i}", "name": f"Alder Foods {p}", "domain": f"a{i}.example"} for i, p in enumerate(places)]
    m = one(desk(people=[person()], crm=crm, messages=[message()]))
    assert m["status"] == "ask"
    assert m["open_questions"] == MAX_DOUBTS + 1 == len(places)


def test_a_doubt_that_is_not_asked_is_still_shown():
    twin = {"id": "C-9", "name": "Alder Foods Group", "domain": "alderfoods.example"}
    m = one(desk(people=[person()], crm=[twin], messages=[message()]))
    assert m["not_asked"] == ["Alder Foods Group"]
    assert one(desk(people=[person()], messages=[message()]))["not_asked"] == []


def test_two_companies_of_one_name_are_told_apart_by_domain():
    ws = desk(people=[person()], billing=[plan("Alder Foods", "alder-foods.example")], messages=[message()])
    assert "Alder Foods (alder.example)" in one(ws)["why"] and "Alder Foods (alder-foods.example)" in one(ws)["why"]


def test_a_blank_approved_line_is_ignored():
    ws = desk(people=[person()], messages=[message()], rules={"claims": ["", "  ", "You can restore one file."]})
    assert "You can restore one file." in one(ws)["draft"]


def test_only_records_joined_by_an_answer_say_so():
    crm = [{"id": "C-1", "name": "Alder Foods", "domain": "alder.example"}]
    ws = desk(people=[person()], crm=crm, messages=[message()], support=[ticket(domain="alder-pay.example")],
              billing=[plan("Alder Foods Ltd", "alder-pay.example", crm_id="C-1"), plan(**TWIN, id="B-2")])
    m = one({**ws, "answers": [{"a": "crm:C-1", "b": "billing:B-2", "same": True}]})
    how = {r["id"]: r["joined"] for r in m["records"]}
    assert how["B-2"] == "Your answer"
    assert how["T-1"] == "Domain alder-pay.example"


def test_a_twin_of_the_same_name_is_shown_with_what_tells_it_apart():
    m = one(desk(people=[person()], support=[ticket("P4", "closed", domain="")], messages=[message()]))
    assert m["not_asked"] == ["Alder Foods (no domain, T-1)"]
