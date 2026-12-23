import os

import pytest
from fastapi.testclient import TestClient

from billpath import api
from billpath.core import MICROS, Billing, prorate

pytestmark = pytest.mark.skipif(not (os.getenv("DATABASE_URL") and os.getenv("REDIS_URL")), reason="needs Postgres and Redis")


@pytest.fixture
def b():
    billing = Billing()
    billing.reset()
    return billing


def test_rating_uses_minimum_and_discount(b):
    short = b.gate("quill", "clinic", "stt-realtime", 4)
    assert (short["billed_quantity"], short["amount_micros"]) == (15, 2000)
    assert b.gate("northline", "support", "stt-realtime", 3600)["amount_micros"] == 384_000


def test_same_request_id_is_charged_once(b):
    first = b.gate("quill", "clinic", "tts", 1000, "r1")
    again = b.gate("quill", "clinic", "tts", 1000, "r1")
    assert (first["amount_micros"], again["code"], again["amount_micros"]) == (30_000, "duplicate", 0)
    assert b.redeliver() == 5
    assert b.reconcile()["duplicates_ignored"] == 5
    assert all(t["difference_micros"] == 0 for t in b.reconcile()["totals"])


def test_gate_refuses_balance_team_cap_rate_and_plan(b):
    assert b.gate("harbor", "app", "llm", 2_000_000)["code"] == "insufficient_balance"
    assert b.gate("northline", "research", "llm", 2_000_000)["code"] == "team_cap"
    codes = [b.gate("harbor", "app", "tts", 1)["code"] for _ in range(20)]
    assert "rate_limited" in codes
    b.launch(("agent", "Agent", "credit", 1, 10_000, 1, 10), ["northline"])
    assert b.gate("quill", "clinic", "agent", 1)["code"] == "not_entitled"


def test_launched_product_is_gated_and_invoiced(b):
    b.launch(("agent", "Agent credits", "credit", 1, 10_000, 1, 10), ["quill"])
    assert b.gate("quill", "clinic", "agent", 3)["amount_micros"] == 100_000
    line = next(x for x in b.invoice("quill")["lines"] if x["name"] == "Agent credits")
    assert (line["quantity"], line["amount_micros"]) == (10, 100_000)


def test_commitment_is_prorated(b):
    assert prorate(310 * MICROS, 11) == (210 * MICROS, 21)
    inv = b.invoice("northline")
    assert inv["due_micros"] == max(210 * MICROS, inv["usage_micros"])


def test_lost_event_and_lost_payment_are_found_and_repaired(b):
    due = b.invoice("quill")["due_micros"]
    b.gate("quill", "clinic", "tts", 5000, "zz-lost")
    assert b.lose_event()["request_id"] == "zz-lost"
    b.top_up("quill", 20 * MICROS, "pay_lost", deliver=0)
    assert {f["ref"] for f in b.reconcile()["findings"]} == {"zz-lost", "pay_lost"}
    assert b.repair() == 2
    assert b.reconcile()["findings"] == []
    assert b.invoice("quill")["due_micros"] == max(0, due + 150_000 - 20 * MICROS)


def test_payment_notice_delivered_twice_credits_once(b):
    before = b.invoice("harbor")["balance_micros"]
    b.top_up("harbor", 20 * MICROS, deliver=2)
    assert b.invoice("harbor")["balance_micros"] == before + 20 * MICROS


def test_http_surface():
    with TestClient(api.app) as client:
        assert client.get("/health").json() == {"ok": True}
        call = {"account": "harbor", "team": "app", "product": "llm", "quantity": 2_000_000}
        assert client.post("/v1/requests", json=call).status_code == 402
        assert client.get("/api/invoices/nobody").status_code == 422
        assert "allowed, metered, billed" in client.get("/").text
