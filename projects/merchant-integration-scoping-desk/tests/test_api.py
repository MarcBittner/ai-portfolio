import json

from mis import llm
from mis.samples import MERCHANTS


def fake(monkeypatch, reply, tier="fallback"):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_gateway", lambda s, p, v, n: (reply, tier, "small model"))


def body(i, **kw):
    m = MERCHANTS[i]
    return {"notes": m["notes"], "events": m["events"], "order_totals": m["order_totals"], **kw}


def test_health_samples_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/samples").json()["merchants"]) == len(MERCHANTS)
    assert client.get("/").status_code == 200
    assert client.get("/api/eval").json()["replay"]["n"] == 8


def test_no_gateway_is_labelled_and_questions_remain(client):
    r = client.post("/api/analyze", json=body(2)).json()
    assert r["model"]["ran"] is False and "rule-based" in r["model"]["label"]
    assert r["profile"]["platform"]["value"] == "unknown" and len(r["plan"]["questions"]) == 2


def test_model_fills_unknowns_with_quote_and_is_labelled(client, monkeypatch):
    fake(monkeypatch, json.dumps({"platform": "custom", "platform_quote": "built our own storefront",
                                  "capture": "on_ship", "capture_quote": "only take the money once the box leaves our warehouse"}))
    r = client.post("/api/analyze", json=body(2)).json()
    assert r["model"]["ran"] and r["model"]["tier"] == "fallback"
    assert r["profile"]["platform"]["source"] == "model" and r["plan"]["ready"] and r["plan"]["questions"] == []
    assert any(s["step"].startswith("Authorize-now") for s in r["plan"]["steps"])


def test_hallucinated_quote_is_ignored(client, monkeypatch):
    fake(monkeypatch, json.dumps({"platform": "shopify", "platform_quote": "our Shopify theme", "capture": "unknown", "capture_quote": ""}))
    r = client.post("/api/analyze", json=body(2)).json()
    assert r["profile"]["platform"]["value"] == "unknown"


def test_model_not_called_when_rules_read_everything(client, monkeypatch):
    fake(monkeypatch, "{}")
    monkeypatch.setattr(llm, "_gateway", lambda *a: (_ for _ in ()).throw(AssertionError("called")))
    r = client.post("/api/analyze", json=body(0)).json()
    assert r["model"]["ran"] is False and r["plan"]["ready"]


def test_bad_events_are_422(client):
    assert client.post("/api/analyze", json={**body(0), "events": [{"id": "x"}]}).status_code == 422
    assert client.post("/api/brief", json={"result": {}}).status_code == 422


def test_brief_template_without_model(client):
    r = client.post("/api/analyze", json=body(1)).json()
    b = client.post("/api/brief", json={"result": r}).json()
    assert b["tier"] == "offline" and "bigcommerce on stripe" in b["text"] and b["grounded"]
