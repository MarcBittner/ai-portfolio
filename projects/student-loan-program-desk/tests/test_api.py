import pytest
from django.core.management import call_command

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def seeded():
    call_command("seed")


def post(client, url, body=None):
    return client.post(url, body or {}, content_type="application/json")


def state(client):
    return client.get("/api/state").json()


def loan(client, ref):
    return next(x for x in state(client)["loans"] if x["ref"] == ref)


def test_application_to_loan_respects_self_certification_and_right_to_cancel(client):
    base = "/api/applications/APP-2041/"
    assert post(client, base + "decide").json()["status"] == "approved"
    assert post(client, base + "accept").status_code == 200
    blocked = post(client, base + "final-disclosure")
    assert blocked.status_code == 409 and "Self-certification" in blocked.json()["error"]
    post(client, base + "self-certify")
    earliest = post(client, base + "final-disclosure").json()["earliest_disbursement"]
    assert earliest == "2026-12-07"
    early = post(client, base + "disburse", {"on": "2026-12-04"})
    assert early.status_code == 409 and earliest in early.json()["error"]
    assert post(client, base + "disburse", {"on": earliest}).json()["status"] == "disbursed"
    assert loan(client, "LN-2041")["bucket"] == "current"


def test_a_decision_is_not_overwritten(client):
    post(client, "/api/applications/APP-2041/decide")
    assert post(client, "/api/applications/APP-2041/decide").status_code == 409


def test_manual_review_needs_a_note(client):
    post(client, "/api/applications/APP-2046/decide")
    url = "/api/applications/APP-2046/review"
    assert post(client, url, {"approve": False, "note": "no"}).status_code == 409
    declined = post(client, url, {"approve": False, "note": "Registrar could not confirm enrollment"}).json()
    assert declined["decision"]["reasons"] == ["Enrollment could not be verified"]


def test_the_same_processor_reference_posts_once(client):
    before = loan(client, "LN-1004")
    url = "/api/loans/LN-1004/payments"
    post(client, url, {"cents": 5000, "reference": "PAY-X1"})
    again = post(client, url, {"cents": 5000, "reference": "pay-x1"}).json()
    after = loan(client, "LN-1004")
    assert "already posted" in again["message"]
    assert len(after["lines"]) == len(before["lines"]) + 1


def test_call_attempts_stop_at_the_program_limit(client):
    codes = [post(client, "/api/loans/LN-1005/calls").status_code for _ in range(8)]
    assert codes == [200] * 7 + [409]


def test_preview_lists_who_flips_and_publish_keeps_old_decisions(client):
    post(client, "/api/applications/APP-2041/decide")
    url = "/api/programs/nursing-bridge/"
    changes = post(client, url + "preview", {"min_score": 705}).json()["changes"]
    assert [c["ref"] for c in changes] == ["APP-2042", "APP-2043"]
    published = post(client, url + "publish", {"min_score": 705, "note": "Tighten minimum score"}).json()
    assert published["version"] == 2
    assert state(client)["applications"][0]["decision"]["program_version"] == 1


def test_report_ties_out_and_downloads(client):
    assert all(r["difference"] == 0 for r in state(client)["report"])
    assert client.get("/api/report.csv").content.startswith(b"school,program")


def test_bad_input_is_refused(client):
    assert post(client, "/api/loans/LN-1004/payments", {"cents": "x", "reference": "a"}).status_code == 422
    assert post(client, "/api/programs/nursing-bridge/preview", {"rate_bps": 99999}).status_code == 409
    assert post(client, "/api/applications/NOPE-1/decide").status_code == 404
