from fastapi.testclient import TestClient

from faultbench.api import app

client = TestClient(app)

OFF = ON = {"type": "power"}
PREFLIGHT, CLOSE = {"type": "preflight"}, {"type": "close"}


def measure(i, load=False):
    return {"type": "measure", "id": i, "load": load}


def repair(i):
    return {"type": "repair", "id": i}


def run(case, *actions):
    r = client.post("/api/replay", json={"case": case, "actions": list(actions)})
    assert r.status_code == 200, r.text
    return r.json()


def test_traced_repaired_and_handed_back():
    out = run("reboot", measure("cc", True), OFF, measure("j3"), repair("j3"), ON, PREFLIGHT, CLOSE)
    assert "4.41 V" in out["log"][0]["text"]
    assert out["handover"]["operator"].startswith("The power lead")
    assert any("0.92" in e for e in out["handover"]["evidence"])


def test_wrong_repair_leaves_preflight_failing():
    out = run("reboot", measure("cc", True), OFF, repair("battery"), ON, PREFLIGHT, CLOSE)
    assert out["log"][-2]["title"] == "Preflight failed"
    assert out["handover"] is None


def test_no_hand_back_without_having_seen_the_cause():
    out = run("reboot", OFF, repair("j3"), ON, PREFLIGHT, CLOSE)
    assert out["handover"] is None
    assert "nothing you read shows why" in out["log"][-1]["text"]


def test_live_lead_is_not_metered_or_touched():
    out = run("reboot", measure("j3"), repair("j3"), PREFLIGHT)
    assert [e["kind"] for e in out["log"]] == ["refused", "refused", "fail"]


def test_later_repair_voids_an_earlier_pass():
    out = run("video", OFF, measure("j4"), repair("j4"), ON, PREFLIGHT, repair("reflash"), CLOSE)
    assert out["handover"] is None


def test_other_two_cases_close():
    assert run("video", OFF, measure("j4"), repair("j4"), ON, PREFLIGHT, CLOSE)["handover"]
    assert run("radio", {"type": "run", "id": "config"}, repair("baud"), PREFLIGHT, CLOSE)["handover"]


def test_bad_input_is_refused_and_pages_answer():
    for body in ({"case": "nope"}, {"case": "reboot", "actions": [{"type": "shell", "id": "rm"}]}, {"case": "reboot", "actions": [ON] * 61}):
        assert client.post("/api/replay", json=body).status_code == 422
    assert client.get("/health").json() == {"ok": True}
    assert "Field fault bench" in client.get("/").text
    assert set(client.get("/api/start").json()["cases"]) == {"reboot", "video", "radio"}
