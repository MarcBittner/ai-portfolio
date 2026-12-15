import json
import sqlite3

import pytest

from conftest import journal_count, legs
from pocketsuite_demo.engine import sign


def _outcomes(r):
    return [d["outcome"] for d in r["deliveries"]]


def test_duplicate_events_post_once(client, eng):
    r = client.post("/api/chaos/duplicate").json()
    assert _outcomes(r) == ["applied", "duplicate_ignored", "duplicate_ignored"]
    assert legs(r["processor_ref"], "charge") == 1
    assert r["trial_balance"]["balanced"]


def test_refund_before_charge_is_parked_then_applied(client, eng):
    r = client.post("/api/chaos/out_of_order").json()
    assert _outcomes(r) == ["deferred_out_of_order", "applied"]
    assert r["deliveries"][1]["released"][0]["outcome"] == "applied"
    assert r["payment"]["status"] == "refunded"
    assert legs(r["processor_ref"], "refund") == 1 and r["trial_balance"]["balanced"]


def test_delayed_dispute_applies_once_with_fee(client, eng):
    r = client.post("/api/chaos/delayed_dispute").json()
    assert _outcomes(r) == ["deferred_out_of_order", "duplicate_ignored", "applied"]
    assert r["payment"]["status"] == "disputed"
    assert legs(r["processor_ref"], "dispute") == 1 and legs(r["processor_ref"], "dispute_fee") == 1


def test_storm_leaves_the_ledger_balanced_and_reconciled(client, eng):
    r = client.post("/api/chaos/storm").json()
    assert r["trial_balance"]["balanced"] and r["payment"]["status"] == "disputed"
    gaps = client.get("/api/reconcile").json()["gaps"]
    assert all(g["processor_ref"] != r["processor_ref"] for g in gaps)


def test_unknown_scenario_404(client):
    assert client.post("/api/chaos/nope").status_code == 404


def test_replayed_webhook_changes_nothing(client, eng):
    ref = eng.row("SELECT processor_ref r FROM payments WHERE appointment_id=41")["r"]
    body = json.dumps({"id": f"evt_{ref}_charge", "type": "payment.succeeded", "processor_ref": ref,
                       "amount_cents": eng.row("SELECT amount_cents a FROM payments WHERE processor_ref=?", ref)["a"]},
                      sort_keys=True).encode()
    before = journal_count()
    r = client.post("/api/webhooks/processor", content=body, headers={"X-PocketSuite-Signature": sign(body)})
    assert r.status_code == 200 and r.json()["outcome"] == "duplicate_ignored"
    assert journal_count() == before


def test_bad_signature_is_rejected(client):
    body = b'{"id":"evt_x","type":"payment.succeeded","processor_ref":"ch_x","amount_cents":1}'
    r = client.post("/api/webhooks/processor", content=body, headers={"X-PocketSuite-Signature": "sha256=00"})
    assert r.status_code == 400 and r.json()["error"] == "bad_signature"
    assert client.post("/api/webhooks/processor", content=body).status_code == 400


def test_unknown_charge_and_malformed_event(client):
    body = json.dumps({"id": "evt_zz", "type": "payment.succeeded", "processor_ref": "ch_nope",
                       "amount_cents": 100}).encode()
    r = client.post("/api/webhooks/processor", content=body, headers={"X-PocketSuite-Signature": sign(body)})
    assert r.json()["outcome"] == "unknown_charge"
    bad = b'{"id":"x"}'
    r = client.post("/api/webhooks/processor", content=bad, headers={"X-PocketSuite-Signature": sign(bad)})
    assert r.status_code == 422


def test_amount_mismatch_is_rejected(client, eng):
    ref = eng.row("SELECT processor_ref r FROM payments WHERE appointment_id=41")["r"]
    out = eng.deliver_signed({"id": "evt_other", "type": "payment.refunded", "processor_ref": ref,
                              "amount_cents": 1})
    assert out["outcome"] == "rejected_amount_mismatch"


def test_seeded_deliveries_show_all_three_hazards(client):
    outcomes = {d["outcome"] for d in client.get("/api/deliveries?limit=300").json()["deliveries"]}
    assert {"duplicate_ignored", "deferred_out_of_order", "applied_from_deferred"} <= outcomes


def test_ledger_rows_cannot_be_edited_or_deleted(client, eng):
    with pytest.raises(sqlite3.DatabaseError):
        eng.db.execute("UPDATE journal_lines SET debit=debit+1")
    with pytest.raises(sqlite3.DatabaseError):
        eng.db.execute("DELETE FROM journal")


def test_reconciliation_finds_the_planted_gap(client, eng):
    rec = client.get("/api/reconcile").json()
    ref = eng.row("SELECT processor_ref r FROM payments WHERE appointment_id=44")["r"]
    assert not rec["clean"] and len(rec["gaps"]) == 1 and rec["unexpected"] == []
    g = rec["gaps"][0]
    assert g["processor_ref"] == ref and g["type"] == "charge"
    assert rec["difference_cents"] == g["amount_cents"]


def test_repair_posts_an_adjusting_entry_without_touching_history(client, eng):
    ref = eng.row("SELECT processor_ref r FROM payments WHERE appointment_id=44")["r"]
    old = eng.rows("SELECT * FROM journal ORDER BY id")
    old_lines = eng.rows("SELECT * FROM journal_lines ORDER BY id")
    r = client.post("/api/reconcile/repair").json()
    assert len(r["adjustments"]) == 1 and r["after"]["clean"] and r["after"]["difference_cents"] == 0
    assert eng.rows("SELECT * FROM journal ORDER BY id")[: len(old)] == old
    assert eng.rows("SELECT * FROM journal_lines ORDER BY id")[: len(old_lines)] == old_lines
    adj = eng.row("SELECT * FROM journal WHERE kind='adjustment'")
    assert adj["ref"] == ref and "statement line" in adj["memo"]
    assert eng.row("SELECT status FROM payments WHERE processor_ref=?", ref)["status"] == "succeeded"
    assert eng.trial_balance()["balanced"]
    assert client.post("/api/reconcile/repair").json()["adjustments"] == []


def test_late_webhook_after_repair_changes_nothing(client, eng):
    ref = eng.row("SELECT processor_ref r FROM payments WHERE appointment_id=44")["r"]
    client.post("/api/reconcile/repair")
    before = journal_count()
    r = client.post(f"/api/reconcile/late-webhook/{ref}").json()
    assert r["delivery"]["outcome"] == "ignored_state" and r["trial_balance"]["balanced"]
    assert journal_count() == before
    assert client.post("/api/reconcile/late-webhook/ch_nope").status_code == 404


def test_late_webhook_before_repair_heals_the_gap_itself(client):
    ref = client.get("/api/reconcile").json()["gaps"][0]["processor_ref"]
    assert client.post(f"/api/reconcile/late-webhook/{ref}").json()["delivery"]["outcome"] == "applied"
    assert client.get("/api/reconcile").json()["clean"]
