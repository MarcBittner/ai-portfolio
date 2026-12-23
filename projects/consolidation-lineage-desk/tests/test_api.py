from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from conslineage import db, ledger
from conslineage.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    db.reset()


def row(label, books="all"):
    report = client.get(f"/api/report?books={books}").json()
    return next(r for r in report["rows"] if r["label"] == label)["values"]


@pytest.mark.parametrize("books", ["all", "US", "UK", "DE"])
def test_every_cell_ties_to_its_transactions(books):
    report = client.get(f"/api/report?books={books}").json()
    for r in report["rows"]:
        if not r["account"]:
            continue
        for month, value in zip(report["months"], r["values"]):
            trace = client.get(f"/api/lineage?books={books}&month={month['id']}&account={r['account']}").json()
            assert trace["ties"] and trace["total"] == value


def test_foreign_lines_use_the_month_rate():
    trace = client.get("/api/lineage?books=UK&month=2026-11&account=Payroll").json()
    for line in trace["lines"]:
        assert line["rate"] == "1.2987"
        assert Decimal(line["usd"]) == (Decimal(line["amount"]) * Decimal("1.2987")).quantize(ledger.CENT, "ROUND_HALF_UP")


def test_intercompany_fees_are_left_out_of_the_group():
    report = client.get("/api/report").json()
    assert not any("Intercompany" in r["label"] for r in report["rows"])
    assert report["eliminated"][0] == "15500.00"
    assert client.get("/api/lineage?month=2026-11&account=Intercompany fee income").status_code == 404


def test_agent_draft_is_rejected_and_nothing_changes():
    before = client.get("/api/report").json()
    result = client.post("/api/sync", json={"method": "agent"}).json()
    rebuild = result["checks"][0]
    assert not result["published"] and not rebuild["passed"]
    named = " ".join(rebuild["detail"])
    assert "Software, Nov" in named and "Marketing, Nov" in named and "Product revenue, Nov" in named
    assert len(rebuild["detail"]) == 3
    assert client.get("/api/report").json() == before
    assert len(result["pending"]) == 5
    assert client.get("/api/sync").json()["history"][0]["published"] is False


def test_reviewed_update_publishes_once_and_matches_a_rebuild():
    closed = row("Operating profit")[:2]
    client.post("/api/sync", json={"method": "agent"})
    result = client.post("/api/sync", json={"method": "reviewed"}).json()
    assert result["published"] and all(c["passed"] for c in result["checks"])
    assert {c["month"] for c in result["changed"]} == {"2026-11"}
    assert row("Operating profit")[:2] == closed
    with db.connect() as c:
        published = ledger.stored(c)
        ledger.rebuild(c)
        assert ledger.stored(c) == published
    assert client.post("/api/sync", json={"method": "reviewed"}).status_code == 409


def test_waiting_changes_say_what_they_alter():
    kinds = [c["kind"] for c in client.get("/api/sync").json()["pending"]]
    assert "moved from Software" in kinds and any(k.startswith("was ") for k in kinds)


def test_unknown_input_is_refused():
    assert client.post("/api/sync", json={"method": "other"}).status_code == 422
    assert client.get("/api/report?books=FR").status_code == 422
    assert client.get("/health").status_code == 200
