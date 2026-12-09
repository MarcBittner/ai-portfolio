import pytest
from fastapi.testclient import TestClient

from ftds import api, engine, evalrun, gateway, model
from ftds.data import PACKS, lines

client = TestClient(api.app)


def test_eval_gate_passes():
    r = evalrun.report()
    assert r["gate_passed"], r


def test_every_finding_quotes_its_own_line():
    for pid in PACKS:
        text = {ln["id"]: ln["text"] for ln in lines(pid)}
        assert all(text[f["line"]] == f["quote"] for f in engine.findings(pid))


def test_planted_instruction_is_never_scored_or_sent():
    q = engine.quarantined("portfolio-company")
    assert [x["line"] for x in q] == ["VEN.1"]
    assert "VEN.1" not in [ln["id"] for ln in model.unread(lines("portfolio-company"))]
    with pytest.raises(ValueError):
        engine.scorecard("portfolio-company", {"VEN.1|C1": "met"})


def test_missing_evidence_is_not_green():
    card = engine.scorecard("family-office")
    assert {d["domain"]: d["rating"] for d in card["domains"]}["Continuity"] == "not assessed"
    assert any(i["because"] == "no evidence supplied" for i in card["plan"]["items"])


def test_accepting_a_proposal_moves_the_card():
    before = engine.scorecard("hedge-fund")
    after = engine.scorecard("hedge-fund", {"CON.4|C2": "gap"})
    assert after["gaps"] == before["gaps"] + 1
    assert after["plan"]["cost_k"] > before["plan"]["cost_k"]


def test_approval_gate_and_audit():
    url = "/api/approve/portfolio-company"
    r = client.post(url, json={"approver": "", "open_proposals": 2}).json()
    assert not r["approved"] and len(r["blockers"]) == 3 and r["plan"] is None
    r = client.post(url, json={"approver": "A. Partner", "quarantine_seen": True}).json()
    assert r["approved"] and "100-day" in r["plan"] and r["audit"][1]["result"] == "refused"


def test_bad_input():
    assert client.post("/api/scorecard/nope", json={}).status_code == 404
    assert client.post("/api/scorecard/hedge-fund", json={"accepted": {"ZZ.9|S1": "gap"}}).status_code == 422


def test_off_topic_model_reading_is_rejected():
    sent = model.unread(lines("hedge-fund"))
    assert sent[0]["text"] == "Email and files are in a hosted suite."
    proposals, rejected = model.parse_read("1 S2 GAP\n2 S2 GAP\n3 S2 GAP\n4 C2 GAP", sent)
    assert [p["line"] for p in proposals] == ["INT.2", "INT.4", "CON.4"]
    assert len(rejected) == 1 and rejected[0].startswith("INV.2 read as S2")
    assert not model.parse_read("1 S1 GAP", sent)[0]


def test_topic_check_keeps_every_labelled_reading():
    labelled = [ln for pid in PACKS for ln in lines(pid)] + evalrun.held_out_lines()
    for ln in labelled:
        if ln["truth"]:
            assert model.parse_read(f"1 {ln['truth'][0]} GAP", [ln])[0], ln["text"]


def _wait(job):
    for _ in range(200):
        d = client.get(f"/api/job/{job}").json()
        if d["state"] == "done":
            return d
    raise AssertionError("job never finished")


@pytest.mark.parametrize("tier,used", [("free", True), ("offline", False)])
def test_model_read_is_labelled_and_offline_is_not_used(monkeypatch, tier, used):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "1 S2 GAP\n2 S2 GAP", "tier": tier, "label": "x", "model": "m", "ms": 1})
    d = _wait(client.post("/api/read/hedge-fund").json()["job"])
    assert d["model"]["tier"] == tier
    assert d["ok"] is used and ("proposals" in d) is used


def test_page_and_health():
    assert client.get("/health").json()["status"] == "ok"
    assert "Technology diligence scorecard" in client.get("/").text
