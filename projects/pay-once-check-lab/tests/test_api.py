import os

import pytest
from fastapi.testclient import TestClient

from payonce import api, claims


@pytest.fixture(scope="module")
def web():
    with TestClient(api.app) as c:
        yield c


def write(web, key=None, **change):
    body = {"payer": "Alder Books", "payee": "Jo Tarn", "amount_cents": 4_210, "memo": "Invoice 7", **change}
    return web.post("/api/checks", json=body, headers={"X-Visitor": "visitor-test", "Idempotency-Key": key or os.urandom(8).hex()})


def test_a_check_from_written_to_paid(web):
    check = write(web).json()
    assert check["held"] is None and check["bank_cents"] == 0
    url = f"/api/checks/{check['id']}"
    r = web.post(f"{url}/deposit", json={"kind": "instant", "bank": "loses_answer"}).json()
    assert r["held"]["state"] == "unknown" and "may already be paid" in r["note"]
    blocked = web.post(f"{url}/deposit", json={"kind": "ach"})
    assert blocked.status_code == 409 and "has not answered" in blocked.json()["detail"]
    r = web.post(f"{url}/recover").json()
    assert (r["held"]["state"], r["bank_cents"], r["booked_cents"]) == ("done", 4_210, 4_210)
    assert web.post(f"{url}/void").status_code == 409


def test_paper_and_return(web):
    url = f"/api/checks/{write(web).json()['id']}"
    assert web.post(f"{url}/paper").json()["held"]["kind"] == "paper"
    assert web.post(f"{url}/paper/present", json={"amount_cents": 9_999}).status_code == 409
    assert web.post(f"{url}/paper/cancel").json()["held"] is None
    assert web.post(f"{url}/returned").status_code == 409
    web.post(f"{url}/deposit", json={"kind": "ach"})
    assert web.post(f"{url}/returned").json()["booked_cents"] == 0


def test_the_same_request_twice_is_one_check(web):
    key = os.urandom(8).hex()
    assert write(web, key).json()["id"] == write(web, key).json()["id"]
    assert write(web, key, amount_cents=1).status_code == 409


@pytest.mark.parametrize("change", [
    {"amount_cents": 0}, {"amount_cents": 1.5}, {"amount_cents": 10**12}, {"payer": "  "}, {"payee": "x" * 61},
    {"payee": "a\x00b"}, {"memo": "two\nlines"},
])
def test_wrong_input_gets_a_sentence(web, change):
    r = write(web, **change)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_unknown_things(web):
    assert web.get("/api/checks/nothing").status_code == 404
    assert web.post("/api/attacks/nothing", json={}).status_code == 404
    assert web.post("/api/attacks/presses", json={"presses": 900}).status_code == 422


def test_reset_takes_only_the_visitors_checks(web):
    mine = write(web).json()["id"]
    other = claims.write_check(api.app.state.pool, "visitor-other", os.urandom(8).hex(), "P", "Q", 5, "")["id"]
    assert web.delete("/api/checks", headers={"X-Visitor": "visitor-test"}).json()["deleted"] >= 1
    assert web.get(f"/api/checks/{mine}").status_code == 404
    assert web.get(f"/api/checks/{other}").status_code == 200


def test_health_and_attack_list(web):
    assert web.get("/health").json() == {"status": "ok"}
    out = web.get("/api/attacks").json()
    assert len(out["attacks"]) == 5 and "one_live_claim_per_check" in out["index"]


def test_reset_also_takes_the_bank_rows(web):
    check = write(web).json()["id"]
    web.post(f"/api/checks/{check}/deposit", json={"kind": "instant"})
    web.delete("/api/checks", headers={"X-Visitor": "visitor-test"})
    with api.app.state.pool.connection() as c:
        assert c.execute("SELECT count(*) AS n FROM bank_transfers WHERE check_id = %s", (check,)).fetchone()["n"] == 0


@pytest.mark.parametrize("change, sentence", [
    ({"payer": "  "}, "From: must not be empty."),
    ({"payee": "x" * 61}, "To: must be 60 characters or fewer."),
    ({"memo": "two\nlines"}, "Memo: use plain text without line breaks."),
    ({"amount_cents": 0}, "Amount: must be from $0.01 to $1,000,000.00."),
])
def test_wrong_input_is_named_as_on_the_page(web, change, sentence):
    assert write(web, **change).json()["detail"] == sentence


def test_the_reader_has_time_to_ask_the_bank_before_the_recovery_job_does(web):
    assert api.ANSWER_WITHIN >= 60
