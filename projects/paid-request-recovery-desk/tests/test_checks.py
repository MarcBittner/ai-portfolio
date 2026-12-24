import pytest
from world import NOW, by_hand, healthy, join, lost, settings

from paidrequests.checks import report


def breaks(world, **kw):
    r = report(world, settings(**kw))
    return [(i["request_id"], b["kind"]) for i in r["items"] for b in i["breaks"]]


def only(world, **kw):
    r = report(world, settings(**kw))
    assert len(r["items"]) == 1 and len(r["items"][0]["breaks"]) == 1, r["items"]
    return r["items"][0]["breaks"][0]


def test_a_complete_request_is_not_a_break():
    assert breaks(healthy()) == []


def test_paid_without_project_gets_three_steps_in_order():
    b = only(lost())
    assert b["kind"] == "no_project"
    assert [s["op"] for s in b["steps"]] == ["create_project", "create_invoice", "send_confirmation"]
    assert b["choices"] == []


def test_the_time_limit_decides_when_missing_becomes_broken():
    w = lost()
    w["payments"][0]["paid_at"] = "2026-12-07 08:51"
    assert breaks(w, project_minutes=10) == []
    assert breaks(w, project_minutes=9) == [("R-1", "no_project")]


def test_an_unpaid_quote_waits_for_the_client_and_is_no_break():
    w = lost() | {"payments": []}
    assert breaks(w) == []
    failed = lost()
    failed["payments"][0]["status"] = "failed"
    assert breaks(failed) == []


def test_a_project_made_by_hand_is_linked_not_made_again():
    w = lost()
    w["projects"] = [by_hand(9)]
    b = only(w)
    assert [s["op"] for s in b["steps"]] == ["link_project", "create_invoice", "send_confirmation"]
    assert b["steps"][0]["project_id"] == "P-9"


@pytest.mark.parametrize("projects", [
    [by_hand(8), by_hand(9)],
    [by_hand(9, target_lang="ES")],
])
def test_two_candidates_or_a_different_language_wait_for_a_person(projects):
    w = lost()
    w["projects"] = projects
    b = only(w)
    assert b["steps"] == [] and b["owner"] == "Operations"
    assert {c["op"] for c in b["choices"]} == {"link_project", "mark_separate"}


def test_one_handmade_project_cannot_serve_two_requests():
    w = join(lost(1), lost(2))
    w["projects"] = [by_hand(9)]
    r = report(w, settings())
    assert all(b["steps"] == [] for i in r["items"] for b in i["breaks"])


def test_a_project_older_than_the_request_or_of_another_client_is_no_candidate():
    w = lost()
    w["projects"] = [by_hand(8, created_at="2026-12-01 09:00"), by_hand(9, account_id="A-2"), by_hand(7, status="cancelled")]
    assert only(w)["steps"][0]["op"] == "create_project"


def test_a_language_without_a_map_line_is_never_guessed():
    b = only(lost(target_lang="zh-Hant"))
    assert b["steps"] == [] and "zh-Hant" in b["why"]
    s = settings()
    s.language_map += "\nzh-Hant=ZH-TW"
    b = report(lost(target_lang="zh-Hant"), s)["items"][0]["breaks"][0]
    assert b["steps"][0]["op"] == "create_project" and b["steps"][0]["target_lang"] == "ZH-TW"


def test_a_date_that_has_passed_is_not_booked():
    b = only(lost(service="interpreting", needed_by="2026-12-07 08:59"))
    assert b["steps"] == []
    assert [c["op"] for c in b["choices"]] == ["set_date", "refund"]


def test_a_part_payment_waits_for_finance():
    w = lost()
    w["payments"][0]["amount"] = "60.00"
    b = only(w)
    assert b["steps"] == [] and b["owner"] == "Finance"


def test_project_in_another_clients_account_comes_first_and_is_moved():
    w = join(lost(1, needed_by="2026-12-07 10:00"), healthy(2))
    w["projects"][0]["account_id"] = "A-2"
    r = report(w, settings())
    assert [i["request_id"] for i in r["items"]] == ["R-2", "R-1"]
    b = r["items"][0]["breaks"][0]
    assert b["kind"] == "wrong_client" and b["steps"] == [
        {"op": "move_project", "project_id": "P-2", "account_id": "A-1", "label": "Move P-2 to Clinic One"}]


def test_when_form_and_crm_name_different_clients_nobody_is_moved_automatically():
    w = healthy()
    w["deals"][0]["account_id"] = "A-2"
    b = only(w)
    assert b["kind"] == "client_disagrees" and b["steps"] == []


def test_two_projects_for_one_deal_offer_the_one_without_invoice_for_cancelling():
    w = healthy()
    w["projects"].insert(0, by_hand(9, external_ref="D-1", created_at="2026-12-04 10:21", created_by="sync"))
    b = only(w)
    assert b["kind"] == "two_projects" and b["steps"] == []
    assert b["choices"][0]["project_id"] == "P-9"


def test_paid_twice_is_a_refund_for_finance_and_does_not_stop_the_project():
    w = lost()
    w["payments"].append(w["payments"][0] | {"payment_id": "PAY-2", "paid_at": "2026-12-04 18:00"})
    r = report(w, settings())
    kinds = {b["kind"]: b for b in r["items"][0]["breaks"]}
    assert set(kinds) == {"no_project", "paid_twice"}
    assert kinds["no_project"]["steps"][0]["op"] == "create_project"
    assert kinds["paid_twice"]["choices"][0]["payment_id"] == "PAY-2"


def test_wrong_language_wrong_invoice_missing_and_bounced_mail():
    w = healthy()
    w["projects"][0]["target_lang"] = "ES"
    assert only(w)["kind"] == "wrong_language"
    w = healthy()
    w["invoices"][0]["amount"] = "1000.00"
    assert only(w)["kind"] == "wrong_invoice"
    w = healthy() | {"emails": []}
    assert [s["op"] for s in only(w)["steps"]] == ["send_confirmation"]
    w = healthy()
    w["emails"][0]["status"] = "bounced"
    assert only(w)["kind"] == "bounced"


def test_request_without_deal_and_payment_without_deal():
    w = healthy() | {"deals": [], "payments": [], "projects": [], "invoices": [], "emails": []}
    assert only(w)["steps"][0]["op"] == "create_deal"
    w = healthy()
    w["payments"].append({"payment_id": "PAY-7", "deal_id": "D-77", "amount": "5.00", "status": "succeeded", "paid_at": NOW})
    r = report(w, settings())
    assert [p["payment_id"] for p in r["unplaced_payments"]] == ["PAY-7"]


def test_a_refunded_request_is_closed():
    w = lost()
    w["payments"][0]["status"] = "refunded"
    assert breaks(w) == []


def test_totals_worked_out_by_hand():
    w = join(lost(1, quote="100.00"), lost(2, quote="250.50"), healthy(3))
    s = report(w, settings())["summary"]
    assert (s["requests"], s["broken"], s["paid_no_project"], s["money_no_project"]) == (3, 2, 2, "350.50")
