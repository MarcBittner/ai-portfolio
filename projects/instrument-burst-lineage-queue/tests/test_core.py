from fastapi.testclient import TestClient

from burstlab import ai, evaluate, lineage, llm, queue
from burstlab.api import app

client = TestClient(app)


def test_protected_run_loses_and_duplicates_nothing():
    r = queue.run()
    assert (r["lost"], r["duplicates"], r["stuck_unprocessed"]) == (0, 0, 0)
    assert r["stored"] + r["dead_lettered"] == r["sent"]
    assert r["user_p95_wait_s"] <= 5
    assert len(r["dead_letters"]) == r["dead_lettered"] > 0
    assert max(p["waiting"] for p in r["lag"]) > 100 and r["lag"][-1]["waiting"] < 20


def test_each_protection_matters():
    assert queue.run(ack_after_write=False)["lost"] > 0
    assert queue.run(idempotent=False)["duplicates"] > 0
    assert queue.run(separate_lanes=False)["user_p95_wait_s"] > 60
    assert queue.run(dead_letter=False)["stuck_unprocessed"] > 0


def test_diagnosis_names_each_cause():
    s = dict.fromkeys(["ack_after_write", "idempotent", "separate_lanes", "dead_letter"], False)
    ids = {f["id"] for f in queue.diagnose(queue.run(**s), s)}
    assert ids == {"ack_early", "no_idempotency", "shared_queue", "poison_loop"}
    assert queue.diagnose(queue.run(), {"separate_lanes": True, "dead_letter": True}) == []


def test_other_labs_records_never_reach_the_model(monkeypatch):
    def boom(*_a, **_k):
        raise AssertionError("model called")

    monkeypatch.setattr(llm, "chat", boom)
    d = client.post("/api/ask", json={"user": "alpha scientist", "sample": "S-200",
                                      "question": "show it"}).json()
    assert d["records"] == [] and d["written_by"] == "code"


def test_bad_model_text_is_replaced(monkeypatch):
    monkeypatch.setattr(llm, "chat",
                        lambda *a, **k: llm.Reply("IC50 was 7 nM [R-120].", "free", "m", ""))
    d = ai.answer("ic50?", lineage.trace("S-100", "alpha scientist"))
    assert d["written_by"] == "code" and d["rejected"]["problems"]


def test_note_with_invented_number_is_rejected():
    findings = [{"fact": "18 results were lost", "cause": "c", "fix": "f"}]
    assert ai.check_note("We lost 18 results.", findings) == []
    assert ai.check_note("We lost 900 results.", findings)
    assert ai.check_note("Something broke.", findings)


def test_audit_detects_edits():
    log = lineage.Audit(limit=3)
    for n in range(6):
        log.add("alpha scientist", f"S-{n}", [])
    assert log.verify() and len(log.rows) == 3
    edited = [dict(r) for r in log.rows]
    edited[1]["user"] = "x"
    assert not log.verify(edited)


def test_api_and_eval():
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/").status_code == 200
    assert client.post("/api/burst", json={}).json()["result"]["lost"] == 0
    assert evaluate.run()["passed"]
