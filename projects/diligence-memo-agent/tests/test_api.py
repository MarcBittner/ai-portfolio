from pathlib import Path

from dmemo import evalrun, gateway
from dmemo.corpus import GUIDED_QUESTIONS

HTML = Path(__file__).resolve().parents[1] / "src" / "dmemo" / "static" / "index.html"


def test_health_and_bundle(client):
    assert client.get("/health").json()["status"] == "ok"
    b = client.get("/api/bundle").json()
    assert len(b["docs"]) == 8 and any(p["scan"] for d in b["docs"] for p in d["pages"])
    assert any(p["redactions"] for d in b["docs"] for p in d["pages"])


def test_pii_never_leaves_the_api(client):
    r = client.get("/api/doc/D7/page/1")
    assert "412-55-9087" not in r.text and "[SSN]" in r.text


def test_extract_summary_and_queue(client):
    r = client.post("/api/extract").json()
    s = r["summary"]
    assert s["total"] == 17 and s["established"] + s["routed"] == 17 and s["routed"] == 5
    keys = {q["key"] for q in client.get("/api/queue").json()["items"]}
    assert {"lease_term", "purchase_option", "decommissioning_bond", "ground_rent"} <= keys
    hint = {q["key"]: q["hint"] for q in client.get("/api/queue").json()["items"]}
    assert hint["lease_term"] == {"doc": "D3", "page": 1}


def test_ask_abstain_is_queued_and_idempotent(client):
    r = client.post("/api/ask", json={"question": GUIDED_QUESTIONS[3]}).json()
    assert r["verdict"] == "abstain" and r["queued"] == "decommissioning_bond"
    client.post("/api/ask", json={"question": GUIDED_QUESTIONS[3]})
    items = [q for q in client.get("/api/queue").json()["items"] if q["key"] == "decommissioning_bond"]
    assert len(items) == 1


def test_correction_persists_audits_and_feeds_memo(client):
    client.post("/api/extract")
    bad = client.post("/api/review", json={"key": "lease_term", "action": "correct", "value": "45 years"})
    assert bad.status_code == 422
    ok = client.post("/api/review", json={"key": "lease_term", "action": "correct", "value": "45 years",
                                          "doc": "D3", "page": 1, "note": "read from the image"})
    assert ok.status_code == 200
    terms = {c["term"]: c for c in client.post("/api/extract").json()["claims"]}
    assert terms["lease_term"]["status"] == "corrected" and terms["lease_term"]["value"] == "45 years"
    a = client.get("/api/audit").json()
    assert a["chain_ok"] and any(e["action"] == "correct" and e["target"] == "lease_term" for e in a["entries"])
    m = client.post("/api/memo", json={}).json()
    assert any("45 years" in r["text"] and "reviewer-corrected" in r["text"] for s in m["sections"] for r in s["rows"])


def test_approve_and_absent_rules(client):
    client.post("/api/extract")
    assert client.post("/api/review", json={"key": "lease_term", "action": "approve"}).status_code == 422
    assert client.post("/api/review", json={"key": "ground_rent", "action": "confirm_absent"}).status_code == 422
    assert client.post("/api/review", json={"key": "ground_rent", "action": "approve"}).status_code == 200
    assert client.post("/api/review", json={"key": "purchase_option", "action": "confirm_absent"}).status_code == 200
    assert client.post("/api/review", json={"key": "nope", "action": "approve"}).status_code == 404


def test_audit_detects_tampering(client):
    from dmemo import api
    client.post("/api/extract")
    api.store.db.execute("UPDATE audit SET actor='mallory' WHERE id=2")
    assert client.get("/api/audit").json()["chain_ok"] is False


def test_tenants_are_isolated(client):
    client.post("/api/extract")
    other = {"x-tenant": "other-fund"}
    assert client.get("/api/queue", headers=other).json()["items"] == []
    assert client.get("/api/audit", headers=other).json()["entries"] == []
    assert client.get("/api/doc/D1/page/1", headers=other).status_code == 404
    docs = client.get("/api/bundle", headers=other).json()["docs"]
    assert [d["id"] for d in docs] == ["X1"]
    assert client.get("/api/bundle", headers={"x-tenant": "nobody"}).status_code == 404
    r = client.post("/api/review", json={"key": "ground_rent", "action": "approve"}, headers=other)
    assert r.status_code == 404


def test_memo_lists_open_items_and_never_fills_them(client):
    m = client.post("/api/memo", json={}).json()
    assert m["open_items"] == 5 and m["summary_label"]["source"] == "template"
    text = " ".join(r["text"] for s in m["sections"] for r in s["rows"])
    assert "Decommissioning bond amount: NOT FOUND" in text and "40 years" not in text.replace("last readable", "")


def test_memo_model_summary_with_invented_number_is_rejected(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "Rent is $9,999 per acre.", "tier": "free", "label": "m"})
    m = client.post("/api/memo", json={"use_model": True}).json()
    assert m["summary_label"]["source"] == "template" and "rejected" in m["summary_label"]["note"]
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "Terms are cited; 5 items remain open.", "tier": "free", "label": "m"})
    m = client.post("/api/memo", json={"use_model": True}).json()
    assert m["summary_label"]["source"] == "model"


def test_eval_api_and_gate(client):
    full = client.get("/api/eval").json()
    assert full["gate"]["passed"]
    broken = client.get("/api/eval?variant=no_ocr_repair").json()
    assert not broken["gate"]["passed"] and broken["slices"]["scanned"]["recall"] == 0
    assert client.get("/api/eval?variant=zzz").status_code == 422


def test_eval_reproduces_baseline_exactly():
    import json
    evalrun._cache.clear()
    base = json.loads(evalrun.BASELINE.read_text())
    assert evalrun.run("full")["rows"] == base["rows"]
    evalrun._cache.clear()
    assert evalrun.run("full")["rows"] == base["rows"]


def test_guided_strip_present():
    html = HTML.read_text(encoding="utf-8")
    assert html.count('class="tryit-b"') == 3 and 'id="tryit-look"' in html


def test_sessions_do_not_share_review_state(client):
    a, b = {"x-session": "visitorA"}, {"x-session": "visitorB"}
    client.post("/api/extract", headers=a)
    client.post("/api/review", json={"key": "purchase_option", "action": "confirm_absent"}, headers=a)
    qa = {q["key"]: q["status"] for q in client.get("/api/queue", headers=a).json()["items"]}
    assert qa["purchase_option"] == "confirmed_absent"
    assert client.get("/api/queue", headers=b).json()["items"] == []
