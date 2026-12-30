import pytest
from fastapi.testclient import TestClient

from exam_desk.api import create_app
from exam_desk.core import Desk, Refused


def test_a_request_closes_only_when_the_records_are_clean():
    d = Desk()
    with pytest.raises(Refused, match="Rosa Imani"):
        d.close("access")
    d.complete("rosa")
    d.complete("theo")
    assert "0 open" in d.close("access")


def test_a_mover_loses_the_old_roles_access():
    d = Desk()
    d.complete("theo")
    held = d.people["theo"]["access"]
    assert "Wires: send" not in held and "Ledger: post" in held


def test_a_leaver_keeps_nothing():
    d = Desk()
    d.complete("rosa")
    assert d.people["rosa"]["access"] == []


def test_a_failed_restore_blocks_until_the_job_is_fixed():
    d = Desk()
    d.restore_test("files")
    with pytest.raises(Refused, match="Branch file share"):
        d.close("restores")
    d.restore_test("files")
    assert d.close("restores")


def test_patching_and_vendor_review_clear_their_requests():
    d = Desk()
    for request in ("patching", "vendors"):
        with pytest.raises(Refused):
            d.close(request)
    d.patch("teller")
    d.patch("vpn")
    with pytest.raises(Refused, match="what was agreed"):
        d.review("msp", "")
    d.review("msp", "Credit agreed; weekly call until two clean months.")
    assert d.close("patching") and d.close("vendors")


def test_a_closed_request_reopens_if_the_gap_returns():
    d = Desk()
    d.complete("rosa")
    d.complete("theo")
    d.close("access")
    d.people["rosa"]["access"] = ["Email"]
    assert next(r for r in d.requests() if r["id"] == "access")["status"] == "open"


def test_http_refusal_and_visitors_are_separate():
    client = TestClient(create_app())
    one, two = {"X-Visitor": "one"}, {"X-Visitor": "two"}
    res = client.post("/api/requests/access/close", headers=one)
    assert res.status_code == 409 and "Rosa" in res.json()["detail"]
    client.post("/api/moves/rosa", headers=one)
    assert client.get("/api/state", headers=two).json()["indicators"][0]["value"] == "2"
    assert client.post("/api/moves/nobody", headers=one).status_code == 404
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200
