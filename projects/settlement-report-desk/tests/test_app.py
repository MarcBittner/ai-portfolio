import pytest
from fastapi.testclient import TestClient

from settlement_report_desk import db
from settlement_report_desk.app import app


@pytest.fixture(scope="module")
def client():
    db.load(reset=True)
    with TestClient(app) as c:
        yield c


def test_posted_basis_finds_the_planted_breaks(client):
    s = client.get("/api/summary").json()
    assert s["program_days"] == 6 * 45
    reasons = {r["reason"] for b in s["breaks"] for r in b["reasons"]}
    assert reasons == {"Posted on a different day", "Loaded twice", "Missing from ledger"}
    assert s["unexplained_cents"] == 0


def test_authorized_basis_leaves_only_load_faults(client):
    s = client.get("/api/summary?basis=authorized").json()
    assert sorted((b["program_key"], b["settle_date"]) for b in s["breaks"]) == [
        (1, "2026-11-05"), (2, "2026-10-14"), (3, "2026-10-09"), (4, "2026-10-30"), (5, "2026-10-23")]


def test_lines_add_up_to_the_difference(client):
    s = client.get("/api/summary").json()
    for b in s["breaks"][:3]:
        rows = client.get(f"/api/lines?program_key={b['program_key']}&day={b['settle_date']}").json()
        assert sum(r["effect_cents"] for r in rows) == b["diff_cents"]


def test_rewrite_returns_the_same_rows_faster(client):
    t = client.post("/api/tune").json()
    assert t["same_result"] and t["after"]["rows"] == 6 * 14
    assert t["after"]["ms"] < t["before"]["ms"]


def test_concatenated_search_leaks_and_parameterised_does_not(client):
    leak = client.post("/api/probe/always-true").json()
    assert len(leak["before"]) == 6 and leak["after"] == []
    other = client.post("/api/probe/other-partner").json()
    assert [r["program_name"] for r in other["before"]] == ["Larkspur Health Card"] and other["after"] == []
    assert client.post("/api/probe/anything").status_code == 404


def test_change_request_checks_pass(client):
    assert all(c["passed"] for c in client.get("/api/change").json()["checks"])


def test_model_and_bad_input(client):
    m = client.get("/api/model").json()
    assert m["tables"][0]["table"] == "fact_card_txn"
    assert client.get("/api/summary?basis=x").status_code == 422
    assert client.get("/health").json() == {"status": "ok"}
    assert "Settlement Report Desk" in client.get("/").text
