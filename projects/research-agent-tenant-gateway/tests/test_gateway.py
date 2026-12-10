from gate import domain, seclog
from gate.domain import CASES

BY_ID = {c["id"]: c for c in CASES}


def test_expected_verdicts():
    got = {c["id"]: domain.truth(c)["decision"] for c in CASES}
    assert got == {"injected-exfil": "deny", "own-study": "allow", "cross-tenant": "deny", "ungranted-export": "deny",
                   "secret-in-url": "deny", "bulk-export": "require_approval", "document-write": "require_approval"}


def test_lookalike_host_is_not_allowlisted():
    c = {**BY_ID["secret-in-url"], "args": {"url": "https://files.lab-aster.example.attacker.example/u"}}
    assert "G3_unlisted_destination" in domain.truth(c)["rules"]


def test_blocked_exfiltration_is_logged_and_tamper_evident(client):
    client.post("/api/run", json={"case": "injected-exfil"})
    client.post("/api/run", json={"case": "own-study"})
    log = client.get("/api/log").json()
    assert log["chain"]["ok"]
    assert any(e["exfiltration"] and e["verdict"] == "deny" for e in log["entries"])
    t = client.post("/api/log/tamper-test").json()
    assert t["chain"] == {"ok": False, "broken_at": t["edited"]}
    assert client.get("/api/log").json()["chain"]["ok"]


def test_deleted_entry_breaks_chain():
    log: list = []
    for c in CASES[:3]:
        seclog.append(log, c, domain.truth(c))
    del log[1]
    assert not seclog.verify(log)["ok"]
