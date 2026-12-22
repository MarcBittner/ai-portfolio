import json

from fastapi.testclient import TestClient

from pcf import records, samples
from pcf.api import DEMO_SECRET, app
from pcf.pipeline import Pipeline


def load(p, *keys):
    out = [p.load_file(samples.FILES[k][0], samples.FILES[k][2]) for k in keys]
    p.drain()
    return out


def send(p, key):
    event_id, _, record = samples.EVENTS[key]
    p.accept_event(event_id, record)


def c(p, claim_id):
    return p.store.rows("select * from claim_line where claim_id=?", claim_id)


def test_claim_before_roster_dead_letters_then_replays():
    p = Pipeline()
    load(p, "roster", "claims")
    assert [d["record"]["claim_id"] for d in p.queue.dead_letters()] == ["C5"]
    load(p, "late_roster")
    assert p.queue.redrive() == 1
    p.drain()
    assert c(p, "C5") and not p.queue.dead_letters()


def test_out_of_order_and_redelivery_do_not_change_the_result():
    p = Pipeline()
    load(p, "roster", "claims")
    send(p, "adjust")
    send(p, "stale")
    p.crash_before_ack = 1
    p.drain()
    assert (c(p, "C3")[0]["version"], c(p, "C3")[0]["paid_cents"]) == (3, 790000)
    assert p.queue.depth() == 0
    assert any("delivery 2" in r["detail"] for r in p.store.rows("select detail from audit"))


def test_cancelled_claim_leaves_the_totals():
    p = Pipeline()
    load(p, "roster", "claims")
    before = sum(r["paid_cents"] for r in p.store.panel())
    send(p, "cancel")
    p.drain()
    assert before - sum(r["paid_cents"] for r in p.store.panel()) == 38025


def test_bad_deliveries_queue_nothing():
    p = Pipeline()
    truncated, drift = load(p, "truncated", "drift")
    assert truncated["status"] == drift["status"] == "held"
    assert load(p, "roster", "roster")[1]["status"] == "duplicate"
    assert not p.store.rows("select 1 from claim_line")


def test_webhook_checks_the_signature_of_the_raw_body():
    client = TestClient(app)
    body = json.dumps({"id": "e1", "record": samples.EVENTS["adjust"][2]}).encode()
    headers = {"x-session": "testsession", "x-signature": records.sign(DEMO_SECRET, body)}
    assert client.post("/webhooks/claims", content=body, headers=headers).status_code == 202
    assert client.post("/webhooks/claims", content=body + b" ", headers=headers).status_code == 401
    assert client.get("/health").json() == {"status": "ok"}
    assert "Failure modes" in client.get("/design").text
