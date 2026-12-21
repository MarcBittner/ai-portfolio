import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from hpgr import auth, policy
from hpgr.api import app
from hpgr.audit import Audit

c = TestClient(app)


def new_session():
    sid = c.post("/api/sessions", json={}).json()["session"]
    tok = lambda role: c.post(f"/api/sessions/{sid}/tokens/{role}").json()["token"]  # noqa: E731
    return sid, tok


def test_token_roundtrip_and_failures():
    t = auth.issue("s1", "clinician", "d1", now=1000)
    assert auth.verify(t, "s1", now=1100) == {"role": "clinician", "device": "d1"}
    with pytest.raises(PermissionError, match="expired"):
        auth.verify(t, "s1", now=1000 + 901)
    with pytest.raises(PermissionError, match="another session"):
        auth.verify(t, "s2", now=1100)
    body, sig = t.split(".")
    with pytest.raises(PermissionError, match="bad signature"):
        auth.verify(body + "." + sig[::-1], "s1", now=1100)
    with pytest.raises(PermissionError, match="malformed"):
        auth.verify("junk", "s1")


def test_policy_roles_and_ranges():
    assert policy.check("headset", {"type": "guidance", "text": "x"}) == "role headset may not send guidance"
    assert policy.check("clinician", {"type": "step", "n": 9})
    assert policy.check("clinician", {"type": "guidance", "text": " "})
    assert policy.check("headset", {"type": "telemetry", "angle": "a"})
    assert policy.check("clinician", {"type": "step", "n": 2}) is None
    assert policy.alerts({"angle": 72, "depth_mm": 3}) == ["angle 72 outside 30.0-60.0"]
    assert policy.alerts({"angle": 45}) == []


def test_audit_chain_detects_edit_and_gap():
    a = Audit()
    for i in range(4):
        a.append("s", "clinician", "d", "step", {"n": i + 1}, ts=1.0 + i)
    assert a.verify("s")["ok"]
    a.tamper("s", 3)
    assert a.verify("s") == {"ok": False, "events": 4, "first_bad_seq": 3}
    b = Audit()
    for i in range(3):
        b.append("s", "clinician", "d", "step", {"n": i + 1}, ts=1.0 + i)
    b.db.execute("delete from ev where seq=2")
    assert b.verify("s")["first_bad_seq"] == 3


def test_websocket_relay_authz_and_replay():
    sid, tok = new_session()
    with c.websocket_connect(f"/ws/{sid}?token={tok('clinician')}") as clin, c.websocket_connect(f"/ws/{sid}?token={tok('headset')}") as head:
        clin.receive_json()
        clin.receive_json()
        head.receive_json()
        clin.send_json({"type": "step", "n": 2})
        assert head.receive_json()["event"]["payload"] == {"n": 2}
        clin.receive_json()
        head.send_json({"type": "telemetry", "angle": 72})
        got = clin.receive_json()
        assert got["alerts"] == ["angle 72 outside 30.0-60.0"]
        head.receive_json()
        head.send_json({"type": "guidance", "text": "forged"})
        assert head.receive_json()["type"] == "refused"
    r = c.get(f"/api/sessions/{sid}/replay").json()
    assert r["state"] == {"step": 2, "guidance": 0, "telemetry": 1, "alerts": 1, "refused": 1, "ended": False}
    assert r["chain"]["ok"] and r["events"] == 4
    c.post(f"/api/sessions/{sid}/demo-tamper/2")
    assert c.get(f"/api/sessions/{sid}/verify").json()["first_bad_seq"] == 2


def test_websocket_rejects_bad_token_and_session_mismatch():
    sid, tok = new_session()
    other, _ = new_session()
    for url in (f"/ws/{sid}?token=junk", f"/ws/{other}?token={tok('clinician')}"):
        with c.websocket_connect(url) as ws, pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
        assert e.value.code == 4401


def test_health_index_and_unknown_session():
    assert c.get("/health").json()["status"] == "ok"
    assert "Home procedure guidance relay" in c.get("/").text
    assert c.get("/api/sessions/nope/verify").status_code == 404
    assert c.post("/api/sessions/nope/tokens/clinician").status_code == 404


def test_replay_survives_a_tampered_log():
    sid, tok = new_session()
    with c.websocket_connect(f"/ws/{sid}?token={tok('clinician')}") as clin:
        clin.receive_json()
        clin.send_json({"type": "step", "n": 2})
        clin.receive_json()
    c.post(f"/api/sessions/{sid}/demo-tamper/2")
    r = c.get(f"/api/sessions/{sid}/replay")
    assert r.status_code == 200 and r.json()["chain"]["ok"] is False
