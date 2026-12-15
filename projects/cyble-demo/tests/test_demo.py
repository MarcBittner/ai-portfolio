import re

from cyble_demo import fixtures as fx


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["hosts"] == 40


def test_index_has_three_screens_and_readable_dial(client):
    html = client.get("/").text
    for marker in ("1. Brief", "2. Exposure feed", "3. CTO view", "External assets", "Exposed credentials", "Findings mapped to SOC 2"):
        assert marker in html
    assert re.search(r"\.dial-score\{fill:#fff", html)
    assert "scan a domain you own" in html.lower()


def test_brief_screen_seeded(client):
    b = client.get("/api/brief").json()
    assert b["domain"] == "acme-demo.example" and b["mode"] == "synthetic"
    assert b["score"] == 88 and b["grade"] == "B"
    assert (b["hosts"], b["expiring_certs"], b["forgotten_hosts"]) == (40, 6, 3)
    assert (b["credential_hits"], b["accounts_exposed"], b["open_critical"]) == (14, 9, 5)
    assert len(b["trend"]) == 12 and b["trend"][-1] == 88


def test_assets_tab(client):
    assert client.get("/api/assets").json()["count"] == 40
    exp = client.get("/api/assets?view=expiring").json()["assets"]
    assert [h["name"] for h in exp][:2] == ["files", "partners"] and len(exp) == 6
    forgotten = client.get("/api/assets?view=forgotten").json()["assets"]
    assert len(forgotten) == 3 and all(h["owner"] is None and h["name"].startswith("staging") for h in forgotten)
    assert all(h["host"].endswith(".acme-demo.example") for h in client.get("/api/assets").json()["assets"])
    assert client.get("/api/assets?view=nope").status_code == 422


def test_credentials_tab_masked(client):
    d = client.get("/api/credentials").json()
    assert d["hits"] == 14 and d["accounts"] == 9 and d["pending_reset"] == 14
    for c in d["credentials"]:
        assert re.fullmatch(r"[a-z]\*\*\*\.[a-z]\*\*\*@acme-demo\.example", c["masked"])
        assert c["source"].startswith("synthetic breach #")
    assert any(c["source"] == "synthetic breach #12" for c in d["credentials"])


def test_findings_tab_soc2_labelled(client):
    d = client.get("/api/findings").json()
    assert "no certification is claimed" in d["mapping_note"]
    assert len(d["findings"]) == 15
    assert sum(f["severity"] == "critical" for f in d["findings"]) == 5
    assert all(f["control"] in fx.SOC2 for f in d["findings"])
    assert d["findings"][0]["severity"] == "critical"


def test_cto_view_seeded(client):
    d = client.get("/api/cto").json()
    assert d["kpis"]["open_critical"] == 5 and d["kpis"]["coverage_pct"] == 85 and d["kpis"]["score"] == 88
    assert d["kpis"]["mttr_days"] == 10.1
    assert [r["theme"] for r in d["roadmap"]] == ["Forgotten staging", "Certificate lifecycle", "Access paths"]
    assert "88/100" in d["board_summary"] and "5 critical" in d["board_summary"]
    assert "3 forgotten staging hosts" in d["board_summary"]


def test_remediating_a_critical_changes_everything(client):
    before = client.get("/api/cto").json()
    r = client.post("/api/findings/F-01/status", json={"status": "remediated"})
    assert r.status_code == 200 and r.json()["closed_after_days"] == 74
    after = client.get("/api/cto").json()
    assert after["kpis"]["open_critical"] == 4
    assert after["kpis"]["score"] == 90 and client.get("/api/brief").json()["grade"] == "A"
    assert after["kpis"]["mttr_days"] != before["kpis"]["mttr_days"]
    assert after["board_summary"] != before["board_summary"] and "4 critical" in after["board_summary"]
    assert after["kpis"]["trend"][-1] == 90


def test_accepting_removes_from_score_without_mttr(client):
    mttr = client.get("/api/cto").json()["kpis"]["mttr_days"]
    client.post("/api/findings/F-03/status", json={"status": "accepted"})
    c = client.get("/api/cto").json()["kpis"]
    assert c["score"] == 90 and c["mttr_days"] == mttr
    client.post("/api/findings/F-03/status", json={"status": "open"})
    assert client.get("/api/brief").json()["score"] == 88


def test_status_validation(client):
    assert client.post("/api/findings/F-01/status", json={"status": "fixed"}).status_code == 422
    assert client.post("/api/findings/F-99/status", json={"status": "open"}).status_code == 404


def test_claim_host_raises_coverage_and_clears_forgotten(client):
    r = client.post("/api/assets/staging-old/claim", json={"owner": "Platform"})
    assert r.status_code == 200 and r.json()["monitored"] is True
    assert client.get("/api/cto").json()["kpis"]["coverage_pct"] == 88
    assert client.get("/api/brief").json()["forgotten_hosts"] == 2
    assert client.post("/api/assets/staging-old/claim", json={"owner": "  "}).status_code == 422
    assert client.post("/api/assets/nope/claim", json={"owner": "x"}).status_code == 404


def test_resetting_admin_credentials_closes_linked_finding(client):
    hits = client.get("/api/credentials").json()["credentials"]
    admin = [c for c in hits if c["role"] == "admin"]
    for c in admin[:-1]:
        client.post(f"/api/credentials/{c['id']}/reset")
    assert client.get("/api/brief").json()["open_critical"] == 5
    client.post(f"/api/credentials/{admin[-1]['id']}/reset")
    assert client.get("/api/brief").json()["open_critical"] == 4
    assert client.get("/api/credentials").json()["pending_reset"] == 14 - len(admin)
    f04 = next(f for f in client.get("/api/findings").json()["findings"] if f["id"] == "F-04")
    assert f04["status"] == "remediated"


def test_reset_restores_seed(client):
    client.post("/api/findings/F-01/status", json={"status": "remediated"})
    client.post("/api/assets/demo/claim", json={"owner": "X"})
    assert client.post("/api/reset").json()["score"] == 88
    assert client.get("/api/cto").json()["kpis"]["coverage_pct"] == 85


def test_live_scan_off_by_default(client):
    r = client.post("/api/scan-own", json={"domain": "example.com"})
    assert r.status_code == 403


def test_live_scan_rejects_reserved_when_enabled(client, monkeypatch):
    monkeypatch.setenv("CYBLE_LIVE_SCAN", "1")
    assert client.post("/api/scan-own", json={"domain": "acme-demo.example"}).status_code == 422
    assert client.post("/api/scan-own", json={"domain": "not a domain"}).status_code == 422
