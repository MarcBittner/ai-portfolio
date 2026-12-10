import copy

from keylease import brief
from keylease.broker import Broker, decide, entry_hash, first_bad_entry
from keylease.evaluate import evaluate


def test_eval_passes():
    r = evaluate()
    assert r["ok"], r


def test_ttl_is_clamped_and_lease_expires():
    b = Broker()
    r = b.request("tx-sender-1", "fee-payer", 86400)
    assert r["clamped"] and r["lease"]["ttl_s"] == 300
    lid = r["lease"]["id"]
    assert b.sign(lid, "tx-sender-1", "x")["ok"]
    assert b.sign(lid, "tx-sender-1", "x", advance_s=300)["reason"] == "lease expired"


def test_lease_is_bound_to_its_service():
    b = Broker()
    lid = b.request("tx-sender-1", "fee-payer", 60)["lease"]["id"]
    assert not b.sign(lid, "rpc-edge", "x")["ok"]


def test_public_segment_cannot_reach_signing_keys():
    assert decide("rpc-edge", "fee-payer", 60)["rule"] == "segment"


def test_release_key_needs_a_second_person():
    b = Broker()
    pid = b.request("ci-runner", "release-sign", 60)["pending"]
    assert "owns ci-runner" in b.approve(pid, "lee")["reason"]
    assert b.approve(pid, "sam")["ok"]
    assert not b.approve(pid, "sam")["ok"]


def test_log_detects_edit_rehash_and_truncation():
    b = Broker()
    lid = b.request("tx-sender-1", "fee-payer", 60)["lease"]["id"]
    b.sign(lid, "tx-sender-1", "x")
    assert first_bad_entry(b.log, b.head) is None
    edited = copy.deepcopy(b.log)
    edited[1]["actor"] = "someone-else"
    assert first_bad_entry(edited, b.head) == 2
    edited[1]["hash"] = entry_hash(edited[1]["prev"], edited[1])
    assert first_bad_entry(edited, b.head) is not None
    assert first_bad_entry(b.log[:-1], b.head) is not None


def test_drill_revokes_rotates_and_spares_others():
    b = Broker()
    d = b.revoke_drill("tx-sender-1")
    assert d["passed"] and d["keys_rotated"] == ["fee-payer"]
    assert b.versions == {"fee-payer": 2, "webhook-hmac": 1, "release-sign": 1}
    assert len(d["checks"]) == 5
    assert b.revoke_drill("tx-sender-2")["passed"]


def test_note_rejects_bad_drafts():
    d = Broker().revoke_drill("tx-sender-1")
    assert brief.acceptable(brief.facts_note(d), d) is None
    assert brief.acceptable("The drill on tx-sender-1 is done and we are fully secure.", d)
    assert brief.acceptable("In the drill, tx-sender-1 lost 97 leases.", d)
    assert brief.acceptable("The drill went well.", d)


def test_gateway_offline_text_is_never_shown(monkeypatch):
    d = Broker().revoke_drill("tx-sender-1")
    monkeypatch.setattr(brief.llm, "chat", lambda *a, **k: {"text": "[offline] echo", "tier": "offline", "label": "x"})
    assert brief.write(d)["text"] == brief.facts_note(d)
