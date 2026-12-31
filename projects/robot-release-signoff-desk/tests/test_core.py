import copy

from fastapi.testclient import TestClient

from signoff import engine
from signoff.main import app

client = TestClient(app)
PLAN = {"installer": "ab", "health_check": True, "halt_on_failure": True, "fault": "power_cut"}


def decide(candidate, decision="approve", exceptions=(), plan=None, chain=()):
    body = {"candidate": candidate, "decision": decision, "reviewer": "A. Reviewer", "reason": "Reviewed the diff.",
            "exceptions": list(exceptions), "plan": plan or PLAN, "chain": list(chain)}
    return client.post("/api/decide", json=body)


def excepted(candidate):
    return [{"finding": f["id"], "owner": "A. Owner", "reason": "Port closed on robots.", "expires": "2099-01-01"}
            for f in engine.review(candidate)["findings"] if f["severity"] == "block" and f["waivable"]]


def test_open_blocker_refuses_approval():
    r = decide("fleet")
    assert r.status_code == 409 and "open blocker" in r.json()["detail"]


def test_waived_blockers_allow_approval_and_are_recorded():
    r = decide("fleet", exceptions=excepted("fleet"))
    assert r.status_code == 200, r.text
    record = r.json()["record"]
    assert record["decision"] == "approve" and record["exceptions"]


def test_revoked_signing_key_cannot_be_waived():
    r = decide("agent", exceptions=excepted("agent"))
    assert r.status_code == 409 and "cannot be waived" in r.json()["detail"]


def test_expired_exception_does_not_count():
    old = [{**e, "expires": "2020-01-01"} for e in excepted("fleet")]
    assert decide("fleet", exceptions=old).status_code == 409


def test_in_place_installer_strands_robots_on_power_cut():
    bad = engine.rehearse({**PLAN, "installer": "in_place"})
    good = engine.rehearse(PLAN)
    assert bad["counts"]["stranded"] > 0 and good["counts"]["stranded"] == 0
    assert decide("robot", exceptions=excepted("robot"), plan={**PLAN, "installer": "in_place"}).status_code == 409


def test_record_chain_detects_an_edit():
    first = decide("robot", "reject").json()["record"]
    second = decide("fleet", "reject", chain=[first]).json()["record"]
    assert client.post("/api/verify", json={"chain": [first, second]}).json()["ok"]
    edited = copy.deepcopy(first)
    edited["decision"] = "approve"
    out = client.post("/api/verify", json={"chain": [edited, second]}).json()
    assert not out["ok"] and out["first_bad"] == 1
    assert not client.post("/api/verify", json={"chain": [second]}).json()["ok"]


def test_pasted_diff_names_the_line_to_read():
    diff = "--- a/net/client.py\n+++ b/net/client.py\n@@ -1,2 +1,2 @@\n-ctx.check_hostname = True\n+ctx.verify_mode = ssl.CERT_NONE\n"
    hits = client.post("/api/classify", json={"diff": diff}).json()["hits"]
    assert {h["rule"] for h in hits} >= {"tls-off"} and hits[0]["path"] == "net/client.py"
    plain = client.post("/api/classify", json={"diff": "+++ b/docs/a.md\n+hello\n"}).json()["hits"]
    assert plain == []


def test_bad_input_is_refused():
    assert client.get("/api/review/nope").status_code == 404
    assert client.post("/api/classify", json={"diff": "x" * 200_001}).status_code == 422
    assert client.get("/health").json() == {"ok": True}
