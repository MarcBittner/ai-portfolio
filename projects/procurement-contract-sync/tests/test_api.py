import pytest
from fastapi.testclient import TestClient

from procsync import seed
from procsync.api import app

client = TestClient(app)
HARBOR = {"x-api-key": "demo-key-harbor"}
JUNIPER = {"x-api-key": "demo-key-juniper"}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr("procsync.pipeline.BACKOFF_SECONDS", 0)
    seed.reset()


def send(sample, key=HARBOR, mode="ok", payload=None):
    tid = key["x-api-key"].removeprefix("demo-key-")
    message = next(s for s in seed.samples(tid) if s["id"] == sample)
    return client.post("/api/deliveries", headers=key,
                       json={"source": message["source"], "payload": payload or message["payload"], "erp_mode": mode})


def state(key=HARBOR):
    return client.get("/api/state", headers=key).json()


def order(order_id, key=HARBOR):
    return client.get(f"/api/orders/{order_id}", headers=key).json()


def test_the_same_message_twice_posts_once():
    before = state()["erp_documents"]
    assert send("clean").json()["outcome"] == "posted"
    assert send("clean").json()["outcome"] == "duplicate"
    assert state()["erp_documents"] == before + 1


def test_one_order_draws_on_two_contracts_and_a_contract_takes_many_orders():
    send("clean")
    contracts = {c["ref"]: c for c in state()["contracts"]}
    assert contracts["CT-1001"]["orders"] == ["PO-3990", "PO-4001"]
    assert contracts["CT-1002"]["orders"] == ["PO-4001"]
    assert contracts["CT-1001"]["committed"] == 30400


def test_changed_content_under_the_same_revision_is_refused():
    send("clean")
    payload = next(s for s in seed.samples("harbor") if s["id"] == "clean")["payload"]
    payload["po"]["items"][0]["total"] = 1
    assert send("clean", payload=payload).status_code == 409


def test_an_older_revision_is_ignored():
    payload = next(s for s in seed.samples("harbor") if s["id"] == "clean")["payload"]
    payload["po"]["revision"] = 2
    send("clean", payload=payload)
    assert send("clean").json()["outcome"] == "stale"


@pytest.mark.parametrize("mode", ["flaky", "reply_lost"])
def test_retries_never_make_a_second_document(mode):
    before = state()["erp_documents"]
    assert send("clean", mode=mode).json()["outcome"] == "posted"
    assert state()["erp_documents"] == before + 1


def test_an_outage_is_kept_and_retried_later():
    result = send("clean", mode="down").json()
    assert result["outcome"] == "waiting_retry"
    retried = client.post(f"/api/orders/{result['order_id']}/retry", headers=HARBOR).json()
    assert retried["outcome"] == "posted"
    assert client.post(f"/api/orders/{result['order_id']}/retry", headers=HARBOR).status_code == 409


def test_terms_conflict_is_held_then_posted_with_the_contract_terms():
    result = send("terms").json()
    assert result["outcome"] == "held"
    done = client.post(f"/api/orders/{result['order_id']}/resolve", headers=HARBOR, json={"action": "approve"}).json()
    assert done["outcome"] == "posted"
    assert order(result["order_id"])["terms_days"] == 30


def test_over_the_limit_is_held():
    result = send("ceiling").json()
    assert result["outcome"] == "held"
    assert "over its limit" in order(result["order_id"])["issues"][0]["message"]


def test_the_erp_number_is_linked_to_the_same_supplier():
    send("erp_number")
    supplier = next(s for s in state()["suppliers"] if s["name"] == "Northgate Packaging")
    assert supplier["ids"] == ["ERP 0000700101", "P2P SUP-101"]


def test_an_unknown_supplier_and_a_lapsed_contract_are_held_and_cannot_be_approved():
    payload = seed.p2p("PO-9", ("Nobody Ltd", "TX-00-0000", "SUP-900", None), 30, [("Pallets", 100, "CT-0007")])
    result = send("clean", payload=payload).json()
    held = order(result["order_id"])
    assert [i["code"] for i in held["issues"]] == ["new_supplier", "expired"]
    reply = client.post(f"/api/orders/{held['id']}/resolve", headers=HARBOR, json={"action": "approve"})
    assert reply.status_code == 409
    rejected = client.post(f"/api/orders/{held['id']}/resolve", headers=HARBOR, json={"action": "reject"})
    assert rejected.json()["outcome"] == "rejected"


def test_one_customer_cannot_read_or_change_anothers_orders():
    theirs = state(JUNIPER)["orders"][0]["id"]
    assert client.get(f"/api/orders/{theirs}", headers=HARBOR).status_code == 404
    assert client.post(f"/api/orders/{theirs}/retry", headers=HARBOR).status_code == 404
    assert client.get("/api/state", headers={"x-api-key": "nope"}).status_code == 401
    assert {o["supplier_name"] for o in state()["orders"]} == {"Northgate Packaging"}


def test_custom_field_names_are_configuration():
    assert send("clean", key=JUNIPER).json()["outcome"] == "posted"
    assert send("erp_number", key=JUNIPER).json()["outcome"] == "posted"


def test_a_message_missing_a_field_says_which():
    reply = send("clean", payload={"po": {}})
    assert reply.status_code == 422
    assert "po.number" in reply.json()["detail"]
