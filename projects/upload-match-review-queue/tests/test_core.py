import random

import pytest
from fastapi.testclient import TestClient

from reviewqueue import evalset, hashing, llm, note
from reviewqueue.api import KNOWN, app
from reviewqueue.pipeline import LEASE_S, MAX_ATTEMPTS, Refused, Workspace


@pytest.fixture
def ws():
    w = Workspace(KNOWN)
    w.run_sample()
    return w


def by_key(w, partner, key):
    return w.jobs[w.keys[(partner, key)]]


def test_exact_likely_and_unlisted(ws):
    assert by_key(ws, "photo-app", "p1-0001").result["kind"] == "exact"
    assert by_key(ws, "photo-app", "p1-0002").result["kind"] == "likely"
    assert by_key(ws, "photo-app", "p1-0003").state == "cleared"


def test_banded_index_agrees_with_full_scan():
    rng = random.Random(7)
    items = list(KNOWN.items.values())
    for _ in range(200):
        k = rng.choice(items)
        h = k.phash
        for bit in rng.sample(range(64), hashing.LIKELY):
            h ^= 1 << bit
        candidates = {c.id for b in hashing._bands(h) for c in KNOWN.buckets.get(b, [])}
        assert k.id in candidates


def test_duplicate_delivery_makes_one_job(ws):
    assert ws.duplicates == 1
    assert len(ws.jobs) == 9


def test_flaky_job_retries_with_backoff_then_succeeds(ws):
    job = by_key(ws, "file-host", "p2-0001")
    assert (job.attempts, job.state, len(job.errors)) == (3, "review", 2)


def test_corrupt_is_not_retried_and_outage_can_be_replayed(ws):
    corrupt = by_key(ws, "chat-app", "p3-0001")
    outage = by_key(ws, "chat-app", "p3-0002")
    assert (corrupt.state, corrupt.attempts) == ("dead", 1)
    assert (outage.state, outage.attempts) == ("dead", MAX_ATTEMPTS)
    ws.replay(outage.id)
    assert outage.state == "review"
    with pytest.raises(Refused):
        ws.replay(outage.id)


def test_claim_is_exclusive_until_the_lease_expires(ws):
    job = ws.review_queue()[0]
    ws.claim(job.id, "ana")
    with pytest.raises(Refused, match="held by ana"):
        ws.claim(job.id, "ben")
    with pytest.raises(Refused, match="no live claim"):
        ws.decide(job.id, "ben", "confirm", "looks the same to me")
    ws.now += LEASE_S
    with pytest.raises(Refused, match="no live claim"):
        ws.decide(job.id, "ana", "confirm", "looks the same to me")
    ws.claim(job.id, "ben")
    ws.decide(job.id, "ben", "confirm", "same pattern side by side")
    assert job.state == "confirmed"


def test_decision_needs_a_reason(ws):
    job = ws.review_queue()[0]
    ws.claim(job.id, "ana")
    with pytest.raises(Refused, match="reason"):
        ws.decide(job.id, "ana", "reject", "no")


def test_queue_orders_by_priority_then_distance(ws):
    keys = [(j.result["priority"], j.result["distance"]) for j in ws.review_queue()]
    assert keys == sorted(keys)


def test_audit_chain_detects_edit_and_removal(ws):
    entries = [dict(e) for e in ws.audit.entries]
    assert ws.audit.verify(entries)["ok"]
    edited = [dict(e) for e in entries]
    edited[3]["detail"] = "changed"
    assert ws.audit.verify(edited)["broken_at"] == 4
    assert ws.audit.verify(entries[:2] + entries[3:])["broken_at"] == 3


def test_eval_passes_gate():
    report = evalset.run(KNOWN)
    assert report["passed"], report


def test_model_note_is_refused_when_it_decides_or_invents(ws, monkeypatch):
    job = ws.review_queue()[0]
    known = job.result["known"]
    for bad in (f"You should confirm {known}.", f"{known} differs in 777 bits.",
                f"Upload {known} elsewhere.", "Something matched."):
        monkeypatch.setattr(llm, "chat", lambda *a, _b=bad, **k: llm.Reply(_b, "free", "m", ""))
        assert "refused" in note.brief(job)["source"]


def test_note_without_gateway_is_labelled(ws, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = note.brief(ws.review_queue()[0])
    assert out["source"].startswith("rule-based")
    job = ws.review_queue()[0]
    assert note.check(out["text"], note.template(job), job.result["known"]) is None


def test_api_walk(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    h = {"x-session": "test-session-1"}
    s = c.post("/api/sample", headers=h).json()
    first = s["queue"][0]
    def claim(who):
        return c.post(f"/api/jobs/{first}/claim", headers=h, json={"reviewer": who}).status_code

    assert (claim("ana"), claim("ben")) == (200, 409)
    assert c.post(f"/api/jobs/{first}/note", headers=h).json()["text"]
    session = {"session": h["x-session"]}
    assert c.get(f"/api/jobs/{first}/pixels", params=session).status_code == 200
    assert c.get("/api/audit/verify", headers=h).json()["ok"]
    assert not c.get("/api/audit/verify", headers=h, params={"tamper": True}).json()["ok"]
