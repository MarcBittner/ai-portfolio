from fastapi.testclient import TestClient

from tracedrag import pipeline
from tracedrag.api import app

c = TestClient(app)


def ask(**kw):
    return c.post("/api/ask", json={"question": "What is the latest A1c result?", "patient": "P-104"} | kw).json()


def test_answer_comes_from_the_newest_result_with_its_lineage():
    r = ask()
    top = r["sources"][0]
    assert top["record"] == "LAB-001" and "8.4" in r["answer"]
    assert r["dataset"] in top["lineage"] and "OBX" in top["source"]


def test_role_without_access_gets_no_source_and_the_switch_shows_why_it_matters():
    assert ask(role="marketing")["sources"] == []
    assert ask(role="marketing", access=False)["sources"][0]["record"] == "LAB-001"


def test_bad_records_are_held_with_a_reason():
    held = {h["record"]: h["why"] for h in c.post("/api/load", json={}).json()["held"]}
    assert held["LAB-004"] == "Lab value has no unit"
    assert "LAB-003" in held and "LAB-005" in held and "ENC-33" in held and "CLM-7003" in held


def test_release_gate_passes_and_blocks_when_a_guard_is_off():
    good = c.post("/api/score", json={}).json()
    assert good["release"] == "PASS" and good["complete"] == good["total"] and good["leaks"] == 0 and good["bad"] == 0
    assert c.post("/api/score", json={"access": False}).json()["release"] == "BLOCKED"
    assert c.post("/api/score", json={"checks": []}).json()["bad"] > 0


def test_chunks_cut_mid_sentence_lose_answers():
    whole = c.post("/api/score", json={}).json()
    cut = c.post("/api/score", json={"chunking": "fixed"}).json()
    assert cut["complete"] < whole["complete"] and cut["release"] == "BLOCKED"


def test_a_sent_message_is_checked_and_a_broken_one_is_refused():
    msg = c.get("/api/setup").json()["sample"].replace("|182||", "|182|mg/dL|")
    r = ask(question="What is the glucose value?", patient="P-387", messages=[msg])
    assert r["sources"][0]["record"] == "LAB-100"
    bad = c.post("/api/load", json={"messages": ["hello"]})
    assert bad.status_code == 422 and "messages" in bad.json()["detail"]


def test_export_carries_lineage_and_only_loaded_records():
    out = c.get("/api/dataset.jsonl").text
    assert '"record": "LAB-001"' in out and '"record": "LAB-004"' not in out
