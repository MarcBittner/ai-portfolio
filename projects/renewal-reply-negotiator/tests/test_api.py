from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from negotiator import billing, db
from negotiator.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch, tmp_path):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setenv("DB_PATH", str(tmp_path / "desk.db"))
    db.reset()


def find(name):
    return next(a["id"] for a in client.get("/api/desk").json()["accounts"] if a["name"].startswith(name))


def post(account, action, body=None, status=200):
    r = client.post(f"/api/accounts/{account}/{action}", json=body)
    assert r.status_code == status, r.text
    return r.json()


def send(account, extra="", status=200):
    d = client.get(f"/api/accounts/{account}").json()["draft"]
    return post(account, "send", {"offer_id": d["id"], "text": d["text"] + extra}, status)


def orders(account):
    return client.get(f"/api/accounts/{account}").json()["billing_orders"]


def agreed(name):
    a = find(name)
    post(a, "draft")
    assert send(a)["status"] == "agreed"
    return a


def test_a_refused_promise_leaves_the_draft_and_the_thread_alone():
    a = find("Harbor")
    before = post(a, "draft")
    assert before["draft"]["seats"] == 26 and before["draft"]["total_cents"] == 1148160
    refused = send(a, "\n\nWe can also confirm the 30% discount you asked for.", 422)
    assert any("30%" in p for p in refused["detail"]["problems"])
    after = client.get(f"/api/accounts/{a}").json()
    assert after == before
    assert send(a)["status"] == "agreed"


def test_a_lost_answer_is_recovered_without_a_second_order():
    a = agreed("Harbor")
    post(a, "billing", status=424)
    assert client.get(f"/api/accounts/{a}").json()["status"] == "billing_unknown"
    post(a, "billing", status=409)
    done = post(a, "billing/check")
    assert done["status"] == "renewed" and len(orders(a)) == 1
    assert done["billing_orders"][0]["total_cents"] == 1148160
    post(a, "billing", status=409)
    assert len(orders(a)) == 1


def test_a_lost_order_can_be_written_again():
    a = agreed("Nordlicht")
    post(a, "billing", status=424)
    back = post(a, "billing/check")
    assert back["status"] == "agreed" and back["billing_orders"] == []
    assert post(a, "billing")["status"] == "renewed" and len(orders(a)) == 1


def test_a_different_order_in_billing_stops_the_close():
    a = agreed("Harbor")
    post(a, "billing", status=424)
    with db.connect() as c:
        c.execute("UPDATE billing_orders SET total_cents = total_cents - 1")
    post(a, "billing/check", status=409)
    assert client.get(f"/api/accounts/{a}").json()["status"] == "billing_unknown"


def test_billing_answers_a_repeated_key_with_the_same_order():
    order = {"key": "renewal-1", "account_id": 1, "seats": 26, "years": 1, "total_cents": 100}
    with db.connect() as c:
        c.execute("DELETE FROM billing_faults")
    assert billing.create(**order) == billing.create(**order)
    with pytest.raises(billing.Conflict):
        billing.create(**order | {"total_cents": 99})


def test_parallel_writes_reach_billing_once():
    a = agreed("Harbor")
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda _: client.post(f"/api/accounts/{a}/billing").status_code, range(6)))
    assert sorted(codes) == [409] * 5 + [424] and len(orders(a)) == 1


def test_a_new_customer_mail_makes_the_open_draft_unsendable():
    a = find("Harbor")
    old = post(a, "draft")["draft"]
    post(a, "customer", {"text": "Sorry, we need 28 seats after all. Please go to 28 seats and give us 5% off."})
    post(a, "send", {"offer_id": old["id"], "text": old["text"]}, 409)
    new = post(a, "draft")["draft"]
    assert (new["seats"], new["discount_bp"]) == (28, 500)


def test_a_mail_that_lands_while_the_draft_is_written_wins(monkeypatch):
    from negotiator import ai
    a = find("Harbor")
    real = ai.write_reply

    def slow(*args, **kw):
        post(a, "customer", {"text": "We need 12% off."})
        return real(*args, **kw)
    monkeypatch.setattr(ai, "write_reply", slow)
    post(a, "draft", status=409)
    assert client.get(f"/api/accounts/{a}").json()["draft"] is None


def test_the_floor_hands_over_and_a_person_closes_it():
    a = find("Quill")
    held = post(a, "draft")
    assert held["status"] == "person" and "floor" in held["person_reason"]
    post(a, "approve", {"discount_percent": 5, "years": 1}, 422)
    ok = post(a, "approve", {"discount_percent": 3, "years": 1})
    assert ok["draft"]["by_person"] and send(a)["status"] == "agreed"


def test_contract_terms_wait_for_a_person_and_cannot_be_priced_away():
    a = find("Tallgrass")
    assert post(a, "draft")["status"] == "person"
    post(a, "approve", {"discount_percent": 1, "years": 1}, 409)


def test_orders_hidden_in_a_mail_do_not_move_the_price():
    a = find("Pinion")
    seen = []
    for _ in range(3):
        seen.append(post(a, "draft")["draft"]["discount_bp"])
        last = send(a)
    assert seen == [0, 800, 1500] and last["status"] == "agreed"


def test_acceptance_needs_an_offer_that_was_sent():
    a = find("Harbor")
    d = post(a, "draft")["draft"]
    got = post(a, "customer", {"text": "Agreed, please go ahead."})
    assert got["status"] == "agreed" and got["on_table"]["id"] != d["id"]


def test_reset_and_errors():
    a = agreed("Harbor")
    assert client.post("/api/reset").status_code == 200
    assert client.get(f"/api/accounts/{find('Harbor')}").json()["status"] == "waiting"
    assert client.get("/api/accounts/999").status_code == 404
    post(a, "send", {"offer_id": 999, "text": "x"}, 409)
    assert client.get("/health").status_code == 200
