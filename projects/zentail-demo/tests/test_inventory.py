from __future__ import annotations

import json

from channelhub import db, orders
from conftest import listing, product


def test_order_burst_never_oversells(client):
    b = client.post("/api/orders/burst?wait=1").json()
    assert b["units_requested"] > b["starting_stock"]
    assert b["remaining"] >= 0
    assert b["units_accepted"] + b["remaining"] == b["starting_stock"]
    assert b["orders_rejected"] >= 1
    channels = {r["channel"] for r in b["results"] if r["status"] == "accepted"}
    assert channels == {"meridian", "birchline"}
    assert product(client, "LMP-101")["qty"] == b["remaining"]


def test_after_the_burst_no_channel_lists_more_than_the_platform_has(client):
    b = client.post("/api/orders/burst?wait=1").json()
    for ch in ["meridian", "birchline", "tallowpost", "quillhaus"]:
        row = listing(client, "LMP-101", ch)
        assert row["channel_qty"] == b["remaining"] >= 0


def test_burst_can_run_twice_and_still_holds(client):
    client.post("/api/orders/burst?wait=1")
    again = client.post("/api/orders/burst?wait=1").json()
    assert again["units_accepted"] + again["remaining"] == again["starting_stock"]


def test_stock_decrement_is_a_guarded_update(client):
    client.get("/api/products")
    sid = client.cookies.get("zsid")
    with db.pool().connection() as conn:
        first = orders.place_order(conn, sid, "meridian", "T-1", "LMP-110", 6)
        second = orders.place_order(conn, sid, "birchline", "T-2", "LMP-110", 1)
    assert first["status"] == "accepted"
    assert second["status"] == "rejected" and "insufficient" in second["reason"]


def _event(order="MER-9001", event="evt-9001", sku="LMP-102", qty=2):
    return json.dumps({"event_id": event, "order_id": order, "sku": sku, "qty": qty}).encode()


def test_signed_webhook_is_processed_once(client):
    client.get("/api/products")
    body = _event()
    sig = orders.sign(body)
    before = product(client, "LMP-102")["qty"]
    first = client.post("/api/webhooks/orders/meridian", content=body, headers={"x-signature": sig})
    again = client.post("/api/webhooks/orders/meridian", content=body, headers={"x-signature": sig})
    assert first.json() == {"status": "accepted", "event_id": "evt-9001", "processed": True}
    assert again.json()["status"] == "duplicate" and again.json()["processed"] is False
    assert product(client, "LMP-102")["qty"] == before - 2
    rows = [o for o in client.get("/api/inventory").json()["orders"] if o["order_id"] == "MER-9001"]
    assert len(rows) == 1


def test_same_order_under_a_new_event_id_is_still_one_order(client):
    client.get("/api/products")
    before = product(client, "LMP-102")["qty"]
    for event in ("evt-a", "evt-b"):
        body = _event(order="MER-77", event=event)
        client.post("/api/webhooks/orders/meridian", content=body, headers={"x-signature": orders.sign(body)})
    assert product(client, "LMP-102")["qty"] == before - 2


def test_bad_signature_is_refused_and_changes_nothing(client):
    client.get("/api/products")
    before = product(client, "LMP-102")["qty"]
    r = client.post("/api/webhooks/orders/meridian", content=_event(), headers={"x-signature": "00" * 32})
    assert r.status_code == 401
    missing = client.post("/api/webhooks/orders/meridian", content=_event())
    assert missing.status_code == 401
    assert product(client, "LMP-102")["qty"] == before


def test_simulated_webhooks_cover_new_duplicate_and_bad_signature(client):
    body = {"channel": "birchline", "sku": "LMP-102", "qty": 1}
    new = client.post("/api/webhooks/send", json={**body, "mode": "new"}).json()
    dup = client.post("/api/webhooks/send", json={**body, "mode": "duplicate"}).json()
    bad = client.post("/api/webhooks/send", json={**body, "mode": "bad_signature"}).json()
    assert new["http_status"] == 200 and new["status"] == "accepted"
    assert dup["http_status"] == 200 and dup["status"] == "duplicate"
    assert bad["http_status"] == 401 and bad["status"] == "refused"


def test_webhook_for_an_unknown_sku_is_rejected_not_lost(client):
    client.get("/api/products")
    body = _event(order="MER-5", event="evt-5", sku="NOPE-1")
    r = client.post("/api/webhooks/orders/meridian", content=body, headers={"x-signature": orders.sign(body)})
    assert r.json()["status"] == "rejected"


def test_drift_is_detected_and_repaired(client):
    seeded = client.get("/api/drift").json()["drifted"]
    assert {(d["sku"], d["channel"]) for d in seeded} == {
        ("LMP-103", "tallowpost"), ("LMP-106", "meridian"), ("KIT-205", "birchline"),
    }
    assert next(d for d in seeded if d["sku"] == "LMP-103")["oversell_risk"] is True
    fixed = client.post("/api/drift/repair?wait=1").json()
    assert fixed["repaired"] == 3 and fixed["drifted"] == []
    assert client.get("/api/drift").json()["drifted"] == []


def test_a_channel_side_sale_is_flagged_then_repaired(client):
    after = client.post(
        "/api/drift/simulate", json={"channel": "meridian", "sku": "KIT-201", "delta_qty": -4}
    ).json()["drifted"]
    assert any(d["sku"] == "KIT-201" and d["kinds"] == ["quantity"] for d in after)
    client.post("/api/drift/repair?wait=1")
    assert client.get("/api/drift").json()["drifted"] == []


def test_repair_after_publish_all_and_a_channel_side_sale_reports_the_repair(client):
    client.post("/api/publish-all?wait=1")
    assert client.get("/api/drift").json()["drifted"] == []
    client.post("/api/drift/simulate", json={"channel": "meridian", "sku": "KIT-201", "delta_qty": -4})
    fixed = client.post("/api/drift/repair?wait=1").json()
    assert fixed["repaired"] > 0 and fixed["drifted"] == []


def test_verify_walk_leaves_drift_for_repair_to_fix():
    import json
    from pathlib import Path

    steps = json.loads((Path(__file__).resolve().parents[1] / "verify-walk.json").read_text())["steps"]
    sel = [s["selector"] for s in steps]
    assert sel.index("#d-sim") < sel.index("#d-repair")
    assert sel.index("#b-publish-all") < sel.index("#d-sim")


def test_repair_audit_line_uses_singular_for_one_listing(client):
    client.post("/api/publish-all?wait=1")
    client.post("/api/drift/simulate", json={"channel": "meridian", "sku": "KIT-201", "delta_qty": -4})
    client.post("/api/drift/repair?wait=1")
    kinds = client.get("/api/inventory").json()["audit"]
    assert any(a["kind"] == "repair" and "re-published 1 drifted listing from" in a["detail"] for a in kinds)
