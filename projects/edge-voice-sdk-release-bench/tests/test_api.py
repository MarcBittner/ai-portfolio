from fastapi.testclient import TestClient

from edgevoice.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json() == {"ok": True}
    assert "Edge voice SDK release bench" in c.get("/").text


def test_compat_endpoint():
    assert c.get("/api/compat/sneaky").json()["pass"] is False
    assert c.get("/api/compat/nope").status_code == 404


def test_package_and_backend():
    r = c.get("/api/package/linux-aarch64?perturb=true").json()
    assert r["repro"]["identical"] is False and len(r["sbom"]["components"]) > 5
    b = c.post("/api/backend", json={"target": "linux-aarch64", "available": ["gpu-vulkan", "cpu-neon"]}).json()
    assert b["backend"] == "gpu-vulkan"


def test_activate_and_rollout():
    assert c.post("/api/activate", json={}).json()["check"]["ok"]
    assert c.post("/api/activate", json={"tamper": "extend"}).json()["check"]["ok"] is False
    assert c.get("/api/rollout/rogue").json()["halted"]
    assert c.get("/api/rollout/zzz").status_code == 404
    assert len(c.get("/api/fleet").json()["devices"]) == 12
