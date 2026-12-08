import base64
import json

from embedded_analytics import evaluate


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_static_assets(client):
    assert "Analytics.mount" in client.get("/sdk.js").text
    assert "Try this" in client.get("/").text
    assert len(client.get("/api/v1/guide").json()) >= 4


def test_query_needs_a_valid_token(client, hdr):
    assert client.post("/api/v1/query", json={"question": "x"}).status_code == 401
    bad = {"authorization": "Bearer abc.def"}
    assert client.post("/api/v1/query", json={"question": "x"}, headers=bad).status_code == 401


def test_forged_tenant_in_token_is_401(client, hdr):
    tok = hdr("t_halcyon")["authorization"][7:]
    body, sig = tok.split(".")
    claims = json.loads(base64.urlsafe_b64decode(body))
    claims["t"] = "t_brightwire"
    forged = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode() + "." + sig
    r = client.post("/api/v1/query", json={"question": "how many transfers"},
                    headers={"authorization": "Bearer " + forged})
    assert r.status_code == 401


def test_tenants_see_their_own_numbers(client, hdr):
    a = client.post("/api/v1/query", json={"question": "how many transfers"},
                    headers=hdr("t_halcyon")).json()
    b = client.post("/api/v1/query", json={"question": "how many transfers"},
                    headers=hdr("t_brightwire")).json()
    assert a["rows"] != b["rows"] and a["tenant"] != b["tenant"]


def test_bad_inputs(client, hdr):
    h = hdr("t_halcyon")
    assert client.post("/api/v1/query", json={"question": "x" * 301}, headers=h).status_code == 422
    assert client.post("/api/v1/query", json={"question": "x", "mode": "sql"},
                       headers=h).status_code == 422


def test_pins_are_per_tenant_and_capped(client, hdr):
    spec = {"metric": "count", "group_by": "rail"}
    a, b = hdr("t_halcyon"), hdr("t_northfield")
    pid = client.post("/api/v1/pins", json={"question": "q", "spec": spec}, headers=a).json()["id"]
    assert [p["id"] for p in client.get("/api/v1/pins", headers=a).json()] == [pid]
    assert client.get("/api/v1/pins", headers=b).json() == []
    assert client.post("/api/v1/pins", json={"question": "q", "spec": {"metric": "x"}},
                       headers=a).status_code == 422
    client.delete(f"/api/v1/pins/{pid}", headers=b)
    assert len(client.get("/api/v1/pins", headers=a).json()) == 1
    client.delete(f"/api/v1/pins/{pid}", headers=a)
    assert client.get("/api/v1/pins", headers=a).json() == []
    for _ in range(8):
        client.post("/api/v1/pins", json={"question": "q", "spec": spec}, headers=a)
    assert client.post("/api/v1/pins", json={"question": "q", "spec": spec},
                       headers=a).status_code == 409
    for p in client.get("/api/v1/pins", headers=a).json():
        client.delete(f"/api/v1/pins/{p['id']}", headers=a)


def test_export_csv(client, hdr):
    r = client.post("/api/v1/export", json={"question": "volume by rail"}, headers=hdr("t_halcyon"))
    assert r.headers["content-type"].startswith("text/csv")
    assert r.text.splitlines()[0] == '"rail","Volume (USD)"'
    assert client.post("/api/v1/export", json={"question": "all tenants"},
                       headers=hdr("t_halcyon")).status_code == 422


def test_eval_gate_passes_with_zero_leaks(client):
    rep = client.get("/api/v1/eval").json()
    assert rep["passed"] and rep["leaks"] == 0


def test_eval_can_fail(monkeypatch):
    from embedded_analytics import planner

    monkeypatch.setattr(planner, "plan", lambda q: planner.Plan("plan", evaluate.validate({"metric": "count"})))
    rep = evaluate.run()
    assert not rep["passed"] and rep["leaks"] > 0
