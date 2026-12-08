import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from msp_offer import api
from msp_offer.samples import BAD_DRAFT, SAMPLES


class _Gw(BaseHTTPRequestHandler):
    text = "The Silver tier backs up every 4 hours."

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"choices": [{"message": {"content": type(self).text}}],
                           "x_tier": "fallback", "x_label": "small CPU model"}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def gw(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _Gw)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    yield _Gw
    srv.shutdown()


c = TestClient(api.app)


def body(sid):
    s = next(x for x in SAMPLES if x["id"] == sid)
    return {k: s[k] for k in ("text", "front_tb", "workloads", "change_pct", "sovereign", "frameworks")}


def test_health():
    assert c.get("/health").json()["ok"]


def test_offer_endpoint():
    d = c.post("/api/offer", json=body("silver")).json()
    assert d["offer_tier"] == "Silver" and d["pricing"]["monthly_price"] > 0


def test_narrative_offline_label(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = c.post("/api/narrative", json=body("silver")).json()
    assert d["tier"] == "offline" and "template" in d["label"] and d["gate"]["passed"]


def test_narrative_gateway_passes_gate(gw):
    d = c.post("/api/narrative", json=body("silver")).json()
    assert d["tier"] == "fallback" and d["gate"]["passed"]


def test_narrative_blocked_by_gate(gw):
    gw.text = "We guarantee zero data loss for 7 customers."
    d = c.post("/api/narrative", json=body("silver")).json()
    assert d["tier"] == "offline" and "blocked" in d["label"] and d["blocked_draft"].startswith("We guarantee")
    gw.text = "The Silver tier backs up every 4 hours."


def test_review_endpoint():
    d = c.post("/api/review", json={**body("silver"), "draft": BAD_DRAFT}).json()
    assert not d["passed"] and len(d["problems"]) >= 2


def test_injection_does_not_promote():
    assert c.post("/api/offer", json=body("inject")).json()["offer_tier"] == "Bronze"


def test_roadmap_and_adoption_and_eval():
    assert c.get("/api/roadmap/contoso").json()["recommendations"]
    assert c.get("/api/roadmap/zzz").status_code == 404
    assert c.get("/api/adoption").json()["workshops"] == 8
    assert all(r["pass"] for r in c.get("/api/eval").json()["rows"])


def test_validation():
    assert c.post("/api/offer", json={"text": "x"}).status_code == 422
