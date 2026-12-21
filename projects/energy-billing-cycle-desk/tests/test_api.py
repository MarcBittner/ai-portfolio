import pytest
from django.test import Client

from cycle_desk.ledger.models import Invoice
from cycle_desk.ledger.seed import seed

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    seed()
    c = Client()

    def call(method, path, body=None):
        r = getattr(c, method)("/api/" + path, data=body, content_type="application/json")
        return r.status_code, r.json()

    return call


def run(api):
    return api("post", "billing-runs", {"period": "2026-11"})


def test_run_creates_one_invoice_per_customer_and_is_idempotent(api):
    status, first = run(api)
    assert status == 201 and first["invoices_created"] == 5
    status, second = run(api)
    assert second["invoices_created"] == 0 and second["invoices_skipped"] == 5
    assert Invoice.objects.count() == 5


def test_estimated_days_are_flagged_on_the_invoice(api):
    run(api)
    _, invs = api("get", "invoices?account_no=1003")
    assert invs[0]["estimated_days"] == ["2026-11-10", "2026-11-11", "2026-11-12"]


def test_mid_cycle_switch_shows_two_energy_lines(api):
    run(api)
    _, invs = api("get", "invoices?account_no=1002")
    assert [ln["plan_code"] for ln in invs[0]["lines"] if ln["kind"] == "energy"] == ["FLEX", "FIX12"]


def test_duplicate_payment_event_is_not_applied_twice(api):
    run(api)
    ev = {"event_id": "evt-1", "account_no": "1001", "amount_cents": 5000}
    assert api("post", "payments/webhook", ev) == (201, {"duplicate": False, "event_id": "evt-1"})
    assert api("post", "payments/webhook", ev)[1]["duplicate"] is True
    _, customers = api("get", "customers")
    assert customers[0]["paid_cents"] == 5000


def test_webhook_rejects_unknown_account_and_bad_amount(api):
    assert api("post", "payments/webhook", {"event_id": "e", "account_no": "9", "amount_cents": 1})[0] == 404
    assert api("post", "payments/webhook", {"event_id": "e", "account_no": "1001", "amount_cents": 0})[0] == 400


def test_plan_switch_into_an_invoiced_period_is_refused(api):
    run(api)
    status, body = api("post", "customers/1001/plan", {"plan": "FLEX", "effective": "2026-11-20"})
    assert status == 409 and "already invoiced" in body["error"]
    assert api("post", "customers/1001/plan", {"plan": "FLEX", "effective": "2026-12-01"})[0] == 200


def test_health_and_page():
    c = Client()
    assert c.get("/health").json() == {"ok": True}
    assert b"Energy billing cycle desk" in c.get("/").content
