import pytest
from fastapi.testclient import TestClient

from structft.api import app

client = TestClient(app, raise_server_exceptions=False)

GOLD = {
    "invoice document": {
        "invoice_number": "INV-2026-7629", "vendor": "Cedar Ridge Hardware",
        "invoice_date": "2026-07-10", "due_date": "2026-07-24", "currency": "EUR",
        "line_items": [
            {"description": "Shipping crate", "quantity": 1, "unit_price": 249.51},
            {"description": "Standard widget", "quantity": 8, "unit_price": 273.76},
            {"description": "Label roll", "quantity": 7, "unit_price": 312.01},
        ],
        "total": 4623.66,
    },
    "ticket document": {
        "ticket_id": "TCK-54580", "customer_email": "user811@example.com",
        "subject": "Export button does nothing", "priority": "urgent",
        "category": "feature", "product": "Atlas Dashboard",
    },
    "job document": {
        "job_id": "JOB-3623", "title": "Backend Engineer", "company": "Helix Robotics",
        "location": "Raleigh, NC", "remote": True, "employment_type": "contract",
        "salary_min": 66000, "salary_max": 83000, "currency": "GBP",
        "skills": ["kubernetes", "python", "go"],
    },
    "ticket needing 2 repair rounds": {
        "ticket_id": "TCK-58789", "customer_email": "user624@example.com",
        "subject": "Add teammate to account", "priority": "medium", "category": "feature",
        "product": "Ledger Sync",
    },
}


def _samples():
    return {e["title"]: e for e in client.get("/examples").json()["examples"]}


def test_bundled_samples_are_exactly_the_gold_set():
    assert set(_samples()) == set(GOLD)


@pytest.mark.parametrize("title", sorted(GOLD))
def test_sample_extraction_equals_gold(title):
    ex = _samples()[title]
    run = client.post("/extract", json={"kind": ex["kind"], "text": ex["text"],
                                        "provider": "offline"}).json()
    assert run["valid"] and run["output"] == GOLD[title]
    first = run["attempts"][0]
    assert run["first_try_valid"] == (first["output"] == GOLD[title])
    if not run["first_try_valid"]:
        assert run["repair_rounds"] >= 1 and first["errors"]


def test_invoice_sample_currency_fault_is_caught_not_silent():
    ex = _samples()["invoice document"]
    run = client.post("/extract", json={"kind": "invoice", "text": ex["text"],
                                        "provider": "offline"}).json()
    assert run["output"]["currency"] == "EUR"
    for a in run["attempts"]:
        if a["output"]["currency"] != "EUR":
            assert not a["valid"]


def test_route_badge_follows_the_last_run():
    assert '"route: " + run.provider' in client.get("/").text
