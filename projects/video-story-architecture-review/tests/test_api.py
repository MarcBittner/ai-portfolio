from pathlib import Path

from vsar import evalrun, gateway
from vsar.corpus import GUIDED_QUESTIONS

HTML = Path(__file__).resolve().parents[1] / "src" / "vsar" / "static" / "index.html"


def test_health_and_bundle(client):
    assert client.get("/health").json()["status"] == "ok"
    b = client.get("/api/bundle").json()
    assert len(b["docs"]) == 8 and any(p["scan"] for d in b["docs"] for p in d["pages"])
    assert any(p["redactions"] for d in b["docs"] for p in d["pages"])


def test_pii_never_leaves_the_api(client):
    r = client.get("/api/doc/D8/page/1")
    assert "04/12/2013" not in r.text and "[DOB]" in r.text and "maria.lopez" not in r.text


def test_extract_summary_and_queue(client):
    s = client.post("/api/extract").json()["summary"]
    assert s["total"] == 43 and s["established"] + s["routed"] == 43 and s["routed"] == 7
    items = client.get("/api/queue").json()["items"]
    keys = {q["key"] for q in items}
    assert {"agency_price", "definition_of_done", "school_official", "agency_weeks"} <= keys
    hint = {q["key"]: q["hint"] for q in items}
    assert hint["agency_price"] == {"doc": "D5", "page": 1}


def test_ask_abstain_is_queued_and_idempotent(client):
    r = client.post("/api/ask", json={"question": GUIDED_QUESTIONS[3]}).json()
    assert r["verdict"] == "abstain" and r["queued"] == "definition_of_done"
    client.post("/api/ask", json={"question": GUIDED_QUESTIONS[3]})
    items = [q for q in client.get("/api/queue").json()["items"] if q["key"] == "definition_of_done"]
    assert len(items) == 1


def test_correction_persists_audits_and_changes_advice(client):
    client.post("/api/extract")
    before = client.get("/api/advice").json()["agency"]
    bad = client.post("/api/review", json={"key": "agency_price", "action": "correct", "value": "$230,000"})
    assert bad.status_code == 422
    ok = client.post("/api/review", json={"key": "agency_price", "action": "correct", "value": "$175,000",
                                          "doc": "D5", "page": 1, "note": "read from the scan image"})
    assert ok.status_code == 200
    terms = {c["term"]: c for c in client.post("/api/extract").json()["claims"]}
    assert terms["agency_price"]["status"] == "corrected" and terms["agency_price"]["value"] == "$175,000"
    a = client.get("/api/audit").json()
    assert a["chain_ok"] and any(e["action"] == "correct" and e["target"] == "agency_price" for e in a["entries"])
    after = client.get("/api/advice").json()["agency"]
    assert after["score"] > before["score"]
    m = client.post("/api/memo", json={}).json()
    assert m["open_items"] >= 1


def test_approve_and_absent_rules(client):
    client.post("/api/extract")
    assert client.post("/api/review", json={"key": "agency_price", "action": "approve"}).status_code == 422
    assert client.post("/api/review", json={"key": "agency_weeks", "action": "confirm_absent"}).status_code == 422
    assert client.post("/api/review", json={"key": "agency_weeks", "action": "approve"}).status_code == 200
    assert client.post("/api/review", json={"key": "remote_update", "action": "confirm_absent"}).status_code == 200
    assert client.post("/api/review", json={"key": "nope", "action": "approve"}).status_code == 404


def test_audit_detects_tampering(client):
    from vsar import api
    client.post("/api/extract")
    api.store.db.execute("UPDATE audit SET actor='mallory' WHERE id=2")
    assert client.get("/api/audit").json()["chain_ok"] is False


def test_tenants_are_isolated(client):
    client.post("/api/extract")
    other = {"x-tenant": "other-platform"}
    assert client.get("/api/queue", headers=other).json()["items"] == []
    assert client.get("/api/audit", headers=other).json()["entries"] == []
    assert client.get("/api/doc/D1/page/1", headers=other).status_code == 404
    docs = client.get("/api/bundle", headers=other).json()["docs"]
    assert [d["id"] for d in docs] == ["X1"]
    assert client.get("/api/bundle", headers={"x-tenant": "nobody"}).status_code == 404
    r = client.post("/api/review", json={"key": "agency_weeks", "action": "approve"}, headers=other)
    assert r.status_code == 404


def test_advice_endpoint_and_bounds(client):
    a = client.get("/api/advice").json()
    assert a["cost"]["inputs"]["stories_per_month"] == 800 and a["findings"][0]["severity"] == "high"
    big = client.get("/api/advice?pilots=5&stories=3000").json()["cost"]
    assert big["inputs"]["stories_per_month"] == 15000 and big["rows"][0]["recommendation"] == "build"
    assert client.get("/api/advice?pilots=0").status_code == 422
    assert client.get("/api/advice?stories=9999999").status_code == 422


def test_memo_lists_open_items_and_never_fills_them(client):
    client.post("/api/extract")
    m = client.post("/api/memo", json={}).json()
    assert m["summary_label"]["source"] == "template" and m["open_items"] == 9
    text = " ".join(r["text"] for s in m["sections"] for r in s["rows"])
    assert "Definition of Done: open" in text and "Agency fixed price: open" in text


def test_memo_model_summary_with_invented_number_is_rejected(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "The agency costs $9,999.", "tier": "free", "label": "m"})
    m = client.post("/api/memo", json={"use_model": True}).json()
    assert m["summary_label"]["source"] == "template" and "rejected" in m["summary_label"]["note"]
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "Privacy gaps come first, then the agency terms.", "tier": "fallback", "label": "m"})
    m = client.post("/api/memo", json={"use_model": True}).json()
    assert m["summary_label"]["source"] == "model" and "fallback" in m["summary_label"]["note"]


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
    assert html.count('class="tryit-b"') == 4 and 'id="tryit-look"' in html and 'id="p-advice"' in html


def test_sessions_do_not_share_review_state(client):
    a, b = {"x-session": "visitorA"}, {"x-session": "visitorB"}
    client.post("/api/extract", headers=a)
    client.post("/api/review", json={"key": "remote_update", "action": "confirm_absent"}, headers=a)
    qa = {q["key"]: q["status"] for q in client.get("/api/queue", headers=a).json()["items"]}
    assert qa["remote_update"] == "confirmed_absent"
    assert client.get("/api/queue", headers=b).json()["items"] == []
