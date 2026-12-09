import pytest
from fastapi.testclient import TestClient

from practicegate import api, engine, llm
from practicegate import evaluate as ev
from practicegate.session import fid

SID = "test-session-1"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.store._items.clear()
    return TestClient(api.app)


def analyze(client, **kw):
    r = client.post("/api/analyze", json={"session": SID, "case": "main", **kw})
    assert r.status_code == 200, r.text
    return r.json()


def pick(snap, blocked):
    return next(f for f in snap["findings"] if bool(f["blocked"]) is blocked)


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Findings" in client.get("/").text
    assert client.get("/api/meta").json()["title"] == engine.TITLE


def test_main_case_matches_expected_and_ranked(client):
    snap = analyze(client)
    assert {f["id"] for f in snap["findings"]} == engine.EXPECTED["main"]
    pr = [f["priority"] for f in snap["findings"]]
    assert pr == sorted(pr, reverse=True)


def test_clean_case_has_no_findings(client):
    assert analyze(client, case="clean")["findings"] == []


def test_apply_requires_approval(client):
    f = pick(analyze(client), False)
    r = client.post(f"/api/proposals/{f['id']}/apply", json={"session": SID})
    assert r.status_code == 409 and "approval required" in r.json()["error"]


def test_approver_name_required(client):
    f = pick(analyze(client), False)
    r = client.post(f"/api/proposals/{f['id']}/approve", json={"session": SID, "approver": " "})
    assert r.status_code == 422


def test_approve_apply_clears_and_audits(client):
    snap = analyze(client)
    f = pick(snap, False)
    ok = client.post(f"/api/proposals/{f['id']}/approve", json={"session": SID, "approver": "dana"})
    assert ok.json()["status"] == "approved"
    out = client.post(f"/api/proposals/{f['id']}/apply", json={"session": SID}).json()
    assert f["id"] not in {x["id"] for x in out["findings"]}
    assert [e["action"] for e in out["audit"]] == ["approve", "apply (simulated)"]
    assert out["audit"][1]["hash"] != out["audit"][0]["hash"]


def test_blocked_finding_cannot_be_approved(client):
    snap = analyze(client)
    blocked = [f for f in snap["findings"] if f["blocked"]]
    if not blocked:
        pytest.skip("no blocked finding in this domain")
    r = client.post(f"/api/proposals/{blocked[0]['id']}/approve", json={"session": SID, "approver": "dana"})
    assert r.status_code == 409 and "blocked" in r.json()["error"]


def test_unknown_session_and_bad_input(client):
    assert client.get("/api/state", params={"session": "nope"}).status_code == 404
    r = client.post("/api/analyze", json={"session": SID, "items": [{"junk": 1}]})
    assert r.status_code == 422


def test_every_fix_verifies_on_every_case():
    for case, c in engine.CASES.items():
        found = engine.check(c["items"])
        before = {fid(f) for f in found}
        for f in (x for x in found if not x["blocked"]):
            after = {fid(x) for x in engine.check(engine.apply_fix(c["items"], f["rule"], f["subject"]))}
            assert fid(f) not in after and not (after - before), (case, fid(f))


def test_eval_passes_and_fails_when_rule_broken(monkeypatch):
    assert ev.run()["pass"]
    real = engine.check
    monkeypatch.setattr(engine, "check", lambda items: [f for f in real(items) if f["rule"] != next(iter(engine.RULES))])
    assert not ev.run()["pass"]


def test_llm_offline_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = llm.explain("T", "s", {"a": 1}, "fix it", "m")
    assert out.tier == "offline" and "a=1" in out.text


def test_llm_ungrounded_reply_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("This costs 999 dollars.", "fallback", "small model"))
    out = llm.explain("T", "s", {"a": 1}, "fix", "m")
    assert not out.grounded and "rejected" in out.label and "999" not in out.text


def test_llm_grounded_reply_shown(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("Risk with a=1.", "fallback", "small model"))
    out = llm.explain("T", "s", {"a": 1}, "fix", "m")
    assert out.grounded and out.text == "Risk with a=1." and out.label == "small model"


def test_llm_gateway_error_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def boom(p, v):
        raise OSError("down")

    monkeypatch.setattr(llm, "_gateway", boom)
    assert llm.explain("T", "s", {"a": 1}, "fix", "m").tier == "offline"
