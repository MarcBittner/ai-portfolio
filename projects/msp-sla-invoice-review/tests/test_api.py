import copy
import json

import pytest
from fastapi.testclient import TestClient

from slareview.main import app

client = TestClient(app)


@pytest.fixture(scope="module")
def sample():
    return client.get("/api/sample").json()


@pytest.fixture
def body(sample):
    return copy.deepcopy(sample)


def post(body, status=200):
    r = client.post("/api/review", json=body)
    assert r.status_code == status, r.text[:500]
    return r.json()


def ticket(out, number):
    return next(t for t in out["tickets"] if t["ticket"] == number)


def problems(body):
    return [(e["file"], e["line"], e["message"]) for e in post(body, 422)["errors"]]


def test_the_sample_month(body):
    out = post(body)
    assert out["reported_rates"]["resolution"] == 97.8
    assert out["measures"]["resolution"]["contract"] == {"met": 129, "counted": 144}
    d = out["decision"]
    assert (d["rate"], d["credit_percent"], d["to_next_tier"]["tickets"], d["to_target"]) == (89.5, 10, 1, 8)
    # 19,523.00 billed, 1,796.00 not owed, 10% of 16,407.00 as credit.
    assert (out["invoice"]["invoiced"], out["invoice"]["overbilled"], d["credit"]) == (19523.0, 1796.0, 1640.7)
    assert d["pay_now"] == 16086.3 and d["action"] == "notice"


def test_one_accepted_ticket_halves_the_credit_and_withdrawing_restores_it(body):
    first = post(body)
    assert first["weakest"][0]["ticket"] == "4230"
    point = ticket(first, "4230")["findings"][0]
    body["rulings"] = [{"id": point["id"], "note": "Call record sent by the provider"}]
    after = post(body)
    # 130 of 144 is 90.27%, so the 5% tier applies: 16,407.00 * 5% = 820.35.
    assert (after["decision"]["rate"], after["decision"]["credit"]) == (90.2, 820.35)
    assert after["decision"]["pay_now"] == 16906.65
    assert ticket(after, "4230")["resolution"]["result"] == "met"
    assert "4230" not in after["letter"] and "4230" in first["letter"]
    assert "We accepted your evidence on 1 ticket point." in after["letter"]
    body["rulings"] = []
    assert post(body) == first


def test_a_ruling_on_a_point_that_is_gone_is_reported(body):
    body["rulings"] = [{"id": "4230:hold:2026-11-18T13:00", "note": "x"}]
    assert post(body)["stale"] == ["4230:hold:2026-11-18T13:00"]


def test_a_ruling_needs_a_reason(body):
    body["rulings"] = [{"id": "x", "note": ""}]
    assert "note" in problems(body)[0][2]


def test_the_letter_changes_when_the_dispute_period_is_over(body):
    body["review"]["today"] = "2026-12-17"
    out = post(body)
    assert out["decision"]["pay_now"] == 19523.0
    assert "ended on 16 December 2026" in out["letter"] and "$3,436.70 on your next invoice" in out["letter"]


def test_bad_rows_are_named_by_file_and_line(body):
    head = "ticket,opened,priority,requester,summary,reported_response,reported_resolution\n"
    body["files"]["tickets"] = head + "1,yesterday,P2,a,b,met,met\n2,2026-11-03 09:00,P9,a,b,met,met\n"
    body["files"]["events"] = "ticket,at,by,event,value,ref\n7,2026-11-03 09:00,tech,message,,\n"
    found = problems(body)
    assert [(f, n) for f, n, _ in found] == [("tickets", 2), ("tickets", 3), ("events", 2)]


def test_one_wrong_header_is_one_message(body):
    body["files"]["tickets"] = "ticket,opened\n1,2026-11-03 09:00\n"
    assert [(f, n) for f, n, _ in problems(body)] == [("tickets", 1)]


@pytest.mark.parametrize("change, file, word", [
    (lambda b: b["files"].update(invoice="line,kind\n1,user\n"), "invoice", "missing column"),
    (lambda b: b["files"].update(people=""), "people", "empty"),
    (lambda b: b["files"].update(invoice="line,kind,item,quantity,unit_price,ref\n1,user,a,NaN,95,\n"), "invoice", "quantity"),
    (lambda b: b["contract"].update(timezone="Mars/Base"), "contract", "time zone"),
    (lambda b: b["contract"].update(support_end="07:00"), "contract", "support hours"),
    (lambda b: b["contract"].update(sla_target=None), "contract", "sla_target"),
    (lambda b: b["contract"].update(support_start="08:00Z"), "contract", "without a zone"),
    (lambda b: b["files"].update(invoice="line,kind,item,quantity,unit_price,ref\n\u00b2,user,a,1,95,\n"), "invoice", "line number"),
    (lambda b: b["contract"]["targets"].pop("P4"), "contract", "P4"),
    (lambda b: b["review"].update(today="2026-11-20"), "review", "after the month"),
])
def test_wrong_input_is_refused_with_a_reason(body, change, file, word):
    change(body)
    assert any(f == file and word in m for f, _, m in problems(body)), problems(body)


def test_reader_files_with_a_byte_order_mark_and_other_columns_work(body):
    body["files"]["tickets"] = ("\ufeffPriority,Ticket,Opened,Requester,Summary,Reported_Response,Reported_Resolution,Team\r\n"
                                'p2,A-1,2026-11-03 08:00,x,"Mail, slow",Met,Met,East\r\n')
    body["files"]["events"] = ("ticket,at,by,event,value,ref\nA-1,2026-11-03 12:00,Tech,Status,Resolved,\n"
                               "A-1,2026-11-03 08:20,tech,message,,\n")
    out = post(body)
    assert out["measures"]["resolution"]["contract"] == {"met": 1, "counted": 1}
    assert out["decision"]["credit"] == 0


def test_two_visitors_do_not_see_each_other(body):
    other = copy.deepcopy(body)
    other["contract"]["sla_target"] = 80
    assert post(other)["decision"]["action"] != post(body)["decision"]["action"]
    assert client.get("/api/sample").json() == body


def test_too_much_is_refused_before_it_is_read():
    assert client.post("/api/review", content=b"x" * 4_000_001).status_code == 413


def test_text_that_cannot_be_written_back_is_refused(body):
    body["files"]["invoice"] += "999,user,\ud800,1,95,\n"
    r = client.post("/api/review", content=json.dumps(body), headers={"content-type": "application/json"})
    assert r.status_code == 422 and "UTF-8" in r.json()["errors"][0]["message"]


def test_the_letter_lists_only_the_misses_the_provider_did_not_report(body):
    text = post(body)["letter"]
    # Two more tickets are missed on both sides. 4101 ran out in October, so it leaves the count.
    assert "Tickets you did not report as missed" in text
    assert "Not counted in November 2026, because the target ran out or was met in another month: 4101." in text


def test_the_answer_carries_the_date_and_the_tiers_it_was_worked_out_with(body):
    out = post(body)
    assert out["reviewed_on"] == "7 December 2026"
    assert [t["below"] for t in out["credit_tiers"]] == [95, 90, 85]
