import threading

from conftest import sign_session


def test_sign_locks_the_note_in_the_database_and_audits_the_attempt(fresh):
    nid = sign_session(fresh, 1)
    r = fresh.put(f"/api/notes/{nid}", json={"body": "changed after signing"})
    assert r.status_code == 409 and "signed and locked" in r.json()["error"] and "trigger" in r.json()["enforced_by"]
    note = fresh.get("/api/appointments/1").json()["note"]
    assert note["body"] != "changed after signing" and note["status"] == "signed"
    actions = [a["action"] for a in note["audit"]]
    assert actions == ["drafted", "signed", "edit refused"]
    assert note["audit"][1]["sha256"] == note["content_sha256"]
    assert fresh.post(f"/api/notes/{nid}/addendum", json={"body": "late correction"}).status_code == 200
    assert fresh.get("/api/appointments/1").json()["note"]["addenda"][0]["body"] == "late correction"


def test_risk_language_needs_an_acknowledgement_to_sign(fresh):
    d = fresh.post("/api/appointments/5/draft", json={"use_model": False}).json()
    assert fresh.post(f"/api/notes/{d['note_id']}/sign", json={}).status_code == 422
    assert fresh.post(f"/api/notes/{d['note_id']}/sign", json={"ack_risk": True}).status_code == 200


def test_the_database_enforces_the_code_from_timestamps(fresh):
    rows = {r["id"]: r for r in fresh.get("/api/appointments").json()}
    assert [x["cpt"] for x in rows[3]["cpt"]["lines"]] == ["90837"] and rows[3]["minutes"] == 53
    assert [x["cpt"] for x in rows[6]["cpt"]["lines"]] == ["90834", "90785"]
    assert [x["cpt"] for x in rows[5]["cpt"]["lines"]] == ["90839"]


def post_claim(c, note, key, flaky=False):
    return c.post("/api/claims", json={"note_id": note, "flaky": flaky}, headers={"Idempotency-Key": key})


def test_lost_reply_then_retry_with_same_key_makes_one_claim(fresh):
    nid = sign_session(fresh, 1)
    first = post_claim(fresh, nid, "k1", flaky=True)
    assert first.status_code == 504 and first.json()["retry_with_same_key"]
    retry = post_claim(fresh, nid, "k1", flaky=True)
    assert retry.status_code == 200 and retry.json()["replayed"] and retry.json()["clearinghouse_saw_duplicate"]
    again = post_claim(fresh, nid, "k1")
    assert again.json()["id"] == retry.json()["id"]
    ch = fresh.get("/api/clearinghouse").json()
    assert ch["distinct_claims"] == 1 and ch["claims_in_app"] == 1 and ch["calls"] == 2


def test_key_reuse_and_second_key_for_the_same_note_are_refused(fresh):
    a, b = sign_session(fresh, 1), sign_session(fresh, 5)
    assert post_claim(fresh, a, "k").status_code == 200
    assert post_claim(fresh, b, "k").status_code == 422
    other = post_claim(fresh, a, "different-key")
    assert other.status_code == 409 and "already billed" in other.json()["error"]
    assert post_claim(fresh, a, "x").status_code == 409
    no_key = fresh.post("/api/claims", json={"note_id": a})
    assert no_key.status_code == 400


def test_concurrent_double_submit_creates_exactly_one_claim(fresh):
    nid = sign_session(fresh, 3)
    out = []
    t = [threading.Thread(target=lambda: out.append(post_claim(fresh, nid, "same"))) for _ in range(6)]
    [x.start() for x in t]
    [x.join() for x in t]
    assert {r.status_code for r in out} == {200}
    assert len({r.json()["id"] for r in out}) == 1
    assert fresh.get("/api/clearinghouse").json()["distinct_claims"] == 1


def test_unsigned_note_cannot_be_billed(fresh):
    d = fresh.post("/api/appointments/1/draft", json={"use_model": False}).json()
    assert post_claim(fresh, d["note_id"], "k").status_code == 409


def test_remittance_ingest_is_idempotent_and_reconciles_every_outcome(fresh):
    first = fresh.post("/api/remittances/ERA-1208/ingest").json()
    assert first["new_lines"] == 6 and first["duplicate_lines"] == 0
    second = fresh.post("/api/remittances/ERA-1208/ingest").json()
    assert second["new_lines"] == 0 and second["duplicate_lines"] == 6
    fresh.post("/api/remittances/ERA-1216/ingest")
    by = {}
    for c in fresh.get("/api/claims").json():
        by.setdefault(c["status"], []).append(c)
    assert len(by["paid"]) == 5 and len(by["partial"]) == 2 and len(by["denied"]) == 2
    assert {c["denial_code"] for c in by["denied"]} == {"CO-197", "CO-16"}
    for c in by["paid"]:
        assert c["paid_cents"] + c["patient_resp_cents"] == c["allowed_cents"]
    rec = fresh.get("/api/reconciliation").json()
    assert [u["ccn"] for u in rec["unmatched_remittance"]] == ["PDC9999991"]
    assert rec["totals"]["underpaid"] == 3000
    assert all(w["ccn"] != "PDC9999991" for w in rec["awaiting_remittance"])


def test_failing_request_is_traced_to_the_cause_then_fixed(fresh):
    inc = fresh.get("/api/incident").json()
    r = post_claim(fresh, inc["note_id"], "inc-1")
    assert r.status_code == 502 and "AAA-79" in r.json()["error"]
    tr = fresh.get(f"/api/traces/{r.headers['x-trace-id']}").json()
    kinds = [s["kind"] for s in tr["spans"]]
    assert "sql" in kinds and kinds.count("clearinghouse") == 1
    d = tr["diagnosis"]
    assert d["kind"] == "clearinghouse" and d["suggestion"]["code"] == "00441" and d["affected_clients"][0]["payer_code"] == "441"
    assert fresh.get("/api/clearinghouse").json()["claims_in_app"] == 0
    assert fresh.post("/api/incident/fix").json()["repaired_clients"] == 1
    ok = post_claim(fresh, inc["note_id"], "inc-2")
    assert ok.status_code == 200 and ok.json()["payer_code"] == "00441"
    assert fresh.get("/api/incident").json()["constraint"] is True
    assert fresh.get("/api/traces?errors=true").json()[0]["status"] == 502


def test_index_turns_the_sequential_scan_into_an_index_scan(fresh):
    fresh.post("/api/perf/index", json={"action": "drop"})
    before = fresh.get("/api/perf/plan?clinician_id=1").json()
    assert "Seq Scan on claims" in before["plan"] and not before["uses_index"] and before["table_rows"] > 390_000
    made = fresh.post("/api/perf/index", json={"action": "create"}).json()
    assert made["indexed"]
    after = fresh.get("/api/perf/plan?clinician_id=1").json()
    assert "Index Scan using claims_aging" in after["plan"] and after["uses_index"]
    assert after["execution_ms"] < before["execution_ms"]


def test_p50_p95_come_from_real_requests_grouped_by_index_state(fresh):
    fresh.post("/api/perf/index", json={"action": "drop"})
    for _ in range(8):
        assert fresh.get("/api/claims/aging?clinician_id=2").status_code == 200
    fresh.post("/api/perf/index", json={"action": "create"})
    for _ in range(8):
        fresh.get("/api/claims/aging?clinician_id=2")
    rows = {(r["route"], r["index_state"]): r for r in fresh.get("/api/perf/summary").json()}
    slow, fast = rows[("/api/claims/aging", "no index")], rows[("/api/claims/aging", "indexed")]
    assert slow["n"] == 8 and fast["n"] == 8 and slow["p95"] >= slow["p50"] and fast["p50"] < slow["p50"]
    fresh.post("/api/perf/index", json={"action": "drop"})


def test_reset_restores_the_starting_state(client):
    sign_session(client, 1)
    client.post("/api/incident/fix")
    client.post("/api/reset")
    assert client.get("/api/incident").json()["constraint"] is False
    assert client.get("/api/appointments/1").json()["note"] is None
    assert client.get("/api/overview").json()["indexed"] is False
