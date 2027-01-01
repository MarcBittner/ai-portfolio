import asyncio

from fastapi.testclient import TestClient

from dayonegate import count, data
from dayonegate.api import app

ONE = {"x-visitor": "visitor-one-1"}
TWO = {"x-visitor": "visitor-two-2"}


def test_the_120_test_hires_give_no_wrong_access():
    rows = data.testset()
    assert len(rows) == 120 and sum(1 for r in rows if r["trap"]) == 45
    result = asyncio.run(count.run_all())
    assert result["wrong_access"] == 0
    assert result["hires"] == 120 and result["traps"] == 45
    assert result["unneeded_stops"] == len(result["unneeded"])
    assert result["tickets_closed"] > 0 and result["minutes_saved"] > 0


def body(**changes):
    sample = data.sample("finance")
    return {"sample": "finance", "message": sample["message"], "department": "Finance", **changes}


def test_visitors_do_not_share_a_directory_and_reset_clears_it():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        first = client.post("/api/prepare", json=body(), headers=ONE).json()
        assert first["summary"]["already"] == 0
        assert client.post("/api/prepare", json=body(), headers=TWO).json()["summary"]["already"] == 0
        assert client.post("/api/prepare", json=body(), headers=ONE).json()["summary"]["already"] == 11
        assert client.post("/api/reset", headers=ONE).status_code == 200
        assert client.post("/api/prepare", json=body(), headers=ONE).json()["summary"]["already"] == 0


def test_bad_input_is_refused():
    with TestClient(app) as client:
        assert client.post("/api/prepare", json=body(message="x" * 2001)).status_code == 422
        assert client.post("/api/prepare", json=body(sample="nobody")).status_code == 422
        assert client.post("/api/prepare", json=body(department="Legal")).status_code == 422


def test_a_huge_body_is_refused_before_it_is_read():
    with TestClient(app) as client:
        assert client.post("/api/prepare", content=b"x" * 30_000).status_code == 413
