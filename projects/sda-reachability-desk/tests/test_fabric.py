import pytest
from fastapi.testclient import TestClient

from sdadesk import fabric as f
from sdadesk.main import app

FIX = {"T1": ("Group policy", "profile-camera"), "T2": ("Underlay", "mtu-edge2"), "T3": ("Control plane", "lisp-edge3"),
       "T4": ("Group policy", "staff-to-printers"), "T5": ("Fusion firewall", "leak-recorder")}


@pytest.mark.parametrize("t", f.TICKETS, ids=lambda t: t["id"])
def test_each_ticket_fails_where_said_and_its_fix_delivers_without_opening_anything(t):
    step, change = FIX[t["id"]]
    assert f.trace(f.base_state(), t["src"], t["dst"], t["size"])["failed"] == step
    s = f.state_after([change])
    assert f.trace(s, t["src"], t["dst"], t["size"])["delivered"]
    assert all(g["held"] for g in f.guardrails(s))


def test_the_quick_camera_fix_delivers_and_breaks_a_guardrail():
    s = f.state_after(["unknown-to-servers"])
    assert f.trace(s, "camera", "recorder", 600)["delivered"]
    assert [g["rule"] for g in f.guardrails(s) if not g["held"]] == ["An unprofiled device never reaches the video recorder"]


def test_vxlan_overhead_is_counted_at_the_limit():
    s = f.base_state()
    assert f.trace(s, "laptop", "files", 1450)["delivered"]
    assert f.trace(s, "laptop", "files", 1451)["failed"] == "Underlay"


def test_api_traces_reports_and_names_the_wrong_field():
    c = TestClient(app)
    r = c.post("/api/trace", json={"src": "camera", "dst": "recorder", "changes": ["unknown-to-servers"], "ticket": "T1"})
    assert r.json()["delivered"] and "do not deploy" in r.json()["report"]
    for body, field in (({"src": "x", "dst": "files"}, "src"), ({"src": "files", "dst": "files"}, "dst"),
                        ({"src": "laptop", "dst": "files", "changes": ["x"]}, "changes")):
        r = c.post("/api/trace", json=body)
        assert r.status_code == 422 and r.json()["detail"].startswith(field)
    assert c.get("/").status_code == 200
