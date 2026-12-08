import json

from fastapi.testclient import TestClient

from custody_ledger import auth
from custody_ledger.api import app

c = TestClient(app)


def login(role="ops", account=None, ws=None):
    d = c.post("/api/login", json={"role": role, "account": account, "workspace": ws}).json()
    return d["workspace"], {"authorization": "Bearer " + d["token"]}


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "asset-custody-ledger" in c.get("/").text


def test_hold_undo_restores_and_audits():
    ws, ops = login()
    before = c.get("/api/intakes", headers=ops).json()["intakes"]
    assert next(i for i in before if i["id"] == "IN-105")["status"] == "received"
    r = c.post("/api/intakes/IN-105/review", json={}, headers=ops).json()
    assert r["recommendation"] == "hold" and r["reader"]["source"].startswith("offline")
    ev = c.post("/api/intakes/IN-105/decide", json={"action": "hold"}, headers=ops).json()["event"]
    assert ev["payload"]["review"]["flags"] and ev["actor"] == "ops:maya"
    st = {i["id"]: i["status"] for i in c.get("/api/intakes", headers=ops).json()["intakes"]}
    assert st["IN-105"] == "held"
    c.post("/api/ledger/undo", json={"seq": ev["seq"]}, headers=ops)
    st = {i["id"]: i["status"] for i in c.get("/api/intakes", headers=ops).json()["intakes"]}
    assert st["IN-105"] == "received"
    assert c.get("/api/ledger/verify", headers=ops).json()["ok"]
    assert ws


def test_accept_floor_cannot_be_overridden_or_skipped():
    _, ops = login()
    assert c.post("/api/intakes/IN-103/decide", json={"action": "accept", "reason": "please, it is fine"},
                  headers=ops).status_code == 409
    r = c.post("/api/intakes/IN-105/decide", json={"action": "accept"}, headers=ops)
    assert r.status_code == 409 and "override reason" in r.json()["detail"]
    ok = c.post("/api/intakes/IN-105/decide",
                json={"action": "accept", "reason": "inspected by hand, dial change disclosed"}, headers=ops)
    assert ok.status_code == 200
    assert c.post("/api/intakes/IN-101/decide", json={"action": "accept"}, headers=ops).status_code == 200
    assets = c.get("/api/assets", headers=ops).json()["assets"]
    assert len(assets) == 10


def test_customer_isolation_and_roles():
    ws, a = login("customer", "ACC-1")
    _, b = login("customer", "ACC-2", ws)
    mine = c.get("/api/assets", headers=a).json()["assets"]
    assert mine and all(x["account"] == "ACC-1" for x in mine)
    assert c.get(f"/api/assets/{mine[0]['id']}", headers=b).status_code == 404
    assert c.post(f"/api/assets/{mine[0]['id']}/transfer", json={"to": "ACC-2"}, headers=b).status_code == 404
    assert c.get("/api/intakes", headers=a).status_code == 403
    assert c.post("/api/intakes/IN-101/decide", json={"action": "accept"}, headers=a).status_code == 403
    assert c.get("/api/ledger/verify", headers=a).status_code == 403
    led = c.get("/api/ledger", headers=a).json()["events"]
    assert led and all(e["account"] != "ACC-2" for e in led)


def test_transfer_moves_ownership_and_kyc_gate():
    ws, a = login("customer", "ACC-1")
    aid = c.get("/api/assets", headers=a).json()["assets"][0]["id"]
    assert c.post(f"/api/assets/{aid}/transfer", json={"to": "ACC-3"}, headers=a).status_code == 409
    assert c.post(f"/api/assets/{aid}/transfer", json={"to": "ACC-2"}, headers=a).status_code == 200
    assert aid not in {x["id"] for x in c.get("/api/assets", headers=a).json()["assets"]}
    _, b = login("customer", "ACC-2", ws)
    assert aid in {x["id"] for x in c.get("/api/assets", headers=b).json()["assets"]}
    hist = c.get(f"/api/assets/{aid}", headers=b).json()["history"]
    assert [e["type"] for e in hist][-1] == "TRANSFERRED"


def test_tokens_cannot_be_forged():
    _, h = login()
    bad = {"authorization": h["authorization"][:-3] + "abc"}
    assert c.get("/api/assets", headers=bad).status_code == 401
    assert c.get("/api/assets").status_code == 401
    forged = auth.make_token("x" * 12, "ops", None)
    assert c.get("/api/assets", headers={"authorization": "Bearer " + forged}).status_code == 410


def test_webhook_signature_and_idempotency():
    ws, ops = login()
    good = c.post("/api/demo/webhook-request", json={}, headers=ops).json()
    r1 = c.post(good["url"], content=good["body"], headers=good["headers"])
    assert r1.status_code == 200 and not r1.json()["duplicate"]
    again = c.post("/api/demo/webhook-request", json={"replay": True}, headers=ops).json()
    r2 = c.post(again["url"], content=again["body"], headers=again["headers"])
    assert r2.json() == {"duplicate": True, "intake_id": r1.json()["intake_id"]}
    bad = c.post("/api/demo/webhook-request", json={"bad_signature": True}, headers=ops).json()
    assert c.post(bad["url"], content=bad["body"], headers=bad["headers"]).status_code == 401
    tampered = json.loads(good["body"]) | {"weight_g": 1}
    h = dict(good["headers"], **{"x-idempotency-key": "other"})
    assert c.post(good["url"], content=json.dumps(tampered), headers=h).status_code == 401
    ids = [i["id"] for i in c.get("/api/intakes", headers=ops).json()["intakes"]]
    assert r1.json()["intake_id"] in ids


def test_workspaces_are_isolated():
    _, a = login()
    _, b = login()
    c.post("/api/intakes/IN-101/decide", json={"action": "reject", "reason": "duplicate paperwork sent"}, headers=a)
    sb = {i["id"]: i["status"] for i in c.get("/api/intakes", headers=b).json()["intakes"]}
    assert sb["IN-101"] == "received"


def test_tamper_endpoint_and_eval():
    _, ops = login()
    t = c.post("/api/ledger/tamper-check", headers=ops).json()
    assert t["result"]["ok"] is False
    assert c.get("/api/ledger/verify", headers=ops).json()["ok"] is True
    assert c.get("/api/eval").json()["passed"] is True
