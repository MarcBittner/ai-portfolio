import json

import pytest
from fastapi.testclient import TestClient

from cutdesk.api import app, desk
from cutdesk.core import sample, sign

c = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    desk.reset()


def post(src, payload, sig=None):
    body = json.dumps(payload).encode()
    return c.post(f"/webhooks/{src}", content=body, headers={"x-signature": sig or sign(body)})


def test_both_sources_map_to_one_order_shape():
    a = post("storefront", sample("storefront", 1)).json()
    b = post("oms", sample("oms", 2)).json()
    assert a["status"] == b["status"] == "synced"
    o = {x["order_id"]: x for x in c.get("/api/orders").json()}
    assert o["WEB-1"]["qty"] == 2 and o["OMS-2"]["total"] == 320.0


def test_forged_signature_rejected_and_nothing_stored():
    r = post("storefront", sample("storefront", 1), sig="sha256=bad")
    assert r.status_code == 401 and c.get("/api/orders").json() == []


def test_duplicate_event_creates_one_erp_order():
    p = sample("storefront", 1, event="e1")
    post("storefront", p)
    r = post("storefront", p)
    assert r.json()["duplicate"] is True and len(desk.erp.ledger) == 1


def test_missing_mapped_field_names_the_path():
    p = sample("storefront", 1)
    del p["line_items"]
    r = post("storefront", p)
    assert r.status_code == 422 and "line_items.0.sku" in r.json()["missing"]


def test_transient_failure_retried_to_success():
    desk.erp.fail_next = 2
    r = post("storefront", sample("storefront", 1)).json()
    assert r["status"] == "synced" and r["attempts"] == 3


def test_exhausted_retries_dead_letter_then_replay_without_duplicate():
    desk.erp.fail_next = 3
    assert post("storefront", sample("storefront", 1)).status_code == 202
    assert len(desk.dead) == 1
    assert len(c.post("/api/replay").json()["replayed"]) == 1
    assert desk.dead == [] and len(desk.erp.ledger) == 1


def test_go_live_only_after_every_risk_is_shown():
    assert c.get("/api/state").json()["gates"]["go_live"] is False
    for s in ["good-order", "forged", "duplicate", "erp-blip", "erp-down"]:
        c.post("/api/scenario", json={"name": s})
    assert c.get("/api/state").json()["gates"]["go_live"] is False
    c.post("/api/replay")
    assert c.get("/api/state").json()["gates"]["go_live"] is True


def test_graphql_reads_orders_and_rejects_unknown_field():
    post("storefront", sample("storefront", 1))
    r = c.post("/graphql", json={"query": '{ order(id: "WEB-1") { id status erpRef } }'}).json()
    assert r["data"]["order"]["status"] == "synced"
    assert c.post("/graphql", json={"query": "{ orders { nope } }"}).status_code == 400
