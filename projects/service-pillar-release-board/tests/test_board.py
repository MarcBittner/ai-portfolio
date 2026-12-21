import json

from pillarboard.models import Payment, Slot


def post(client, url, body):
    return client.post(url, json.dumps(body), content_type="application/json")


def book(client, key, hour=9, zip3="900", customer="Jo"):
    return post(client, "/api/book", {"customer": customer, "zip3": zip3, "hour": hour, "idem_key": key})


def test_health(client):
    assert client.get("/health").json() == {"ok": True}


def test_match_prefers_same_area_then_rating(client):
    r = book(client, "a").json()
    assert r["status"] == "confirmed" and r["why"].startswith("Ana: same area")
    assert book(client, "b").json()["why"].startswith("Bea: same area")
    assert book(client, "c").json()["why"].startswith("Dee: nearest free area")


def test_same_key_does_not_double_book_or_double_charge(client):
    first = book(client, "dup")
    again = book(client, "dup")
    assert first.status_code == 201 and again.status_code == 200 and again.json()["replay"] is True
    assert Payment.objects.count() == 1
    assert Slot.objects.filter(hour=9, taken=True).count() == 1


def test_full_hour_waitlists_without_charge(client):
    for i in range(4):
        assert book(client, f"k{i}").json()["status"] == "confirmed"
    r = book(client, "late").json()
    assert r["status"] == "waitlisted"
    assert Payment.objects.count() == 4


def test_bad_input_is_refused(client):
    assert post(client, "/api/book", {"customer": "x"}).status_code == 400
    assert book(client, "k", hour=3).status_code == 400
    assert client.post("/api/book", "not json", content_type="application/json").status_code == 400


def test_gate_blocks_only_failing_pillars(client):
    by = {p["pillar"]: p for p in client.get("/api/gate").json()["pillars"]}
    assert by["matching"]["release"] and by["scheduling"]["release"]
    blocked = {n for n, p in by.items() if not p["release"]}
    assert blocked == {"payments", "comms", "compliance"}
    failed = {c["name"] for c in by["payments"]["checks"] if not c["ok"]}
    assert failed == {"coverage", "critical vulnerabilities", "image scanned"}


def test_plan_names_review_as_bottleneck(client):
    p = client.get("/api/plan").json()
    assert p["bottleneck"] == "review" and "Security review" in p["advice"]


def test_wip_limit_refuses_move(client):
    items = {i["title"]: i["id"] for c in client.get("/api/plan").json()["columns"] for i in c["items"]}
    assert post(client, "/api/move", {"id": items["Holiday scheduling rules"], "stage": "release"}).status_code == 200
    r = post(client, "/api/move", {"id": items["Backfill refund ledger"], "stage": "release"})
    assert r.status_code == 409 and "limit" in r.json()["error"]
    assert post(client, "/api/move", {"id": items["Backfill refund ledger"], "stage": "nope"}).status_code == 400
