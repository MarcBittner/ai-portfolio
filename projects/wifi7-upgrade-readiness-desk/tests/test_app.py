import io
import json

from fastapi.testclient import TestClient

from wlanready import data, engine, llm
from wlanready.api import app

client = TestClient(app)


def test_school_fails_on_current_switches_and_passes_after_the_recommended_change():
    before = engine.plan("school", "wifi7", 160, set())
    assert not before["ready"]
    after = engine.plan("school", "wifi7", 160, engine.recommended("school", "wifi7", 160))
    assert after["ready"]


def test_only_failing_switches_are_recommended():
    assert engine.recommended("warehouse", "wifi7", 160) == {"sw-mezz"}


def test_every_site_model_and_width_can_be_planned():
    for site in data.SITES:
        for model in data.AP_MODELS:
            for width in engine.widths(model):
                p = engine.plan(site, model, width, engine.recommended(site, model, width))
                assert p["radio"]["aps"] >= len(data.SITES[site]["areas"])


def test_ap_count_is_the_largest_of_the_three_limits():
    for a in engine.plan("school", "wifi7", 160, set())["radio"]["areas"]:
        assert a["aps"] == max(a["by_coverage"], a["by_clients"], a["by_traffic"])


def test_wpa2_devices_are_kept_off_6ghz():
    roles = {r["key"]: r for r in engine.access("school", "wifi7")["roles"]}
    assert not roles["iot"]["six_ghz"] and roles["staff"]["six_ghz"]
    assert " bands 2.4 5\n" in engine.config("school", "wifi7") + "\n"


def test_guest_and_student_cannot_reach_each_other_or_admin():
    assert not engine.probe("school", "guest", "student")["allowed"]
    assert not engine.probe("school", "student", "student")["allowed"]
    assert not engine.probe("school", "student", "admin")["allowed"]
    assert engine.probe("school", "staff", "files")["allowed"]


def test_pilot_alerts_hold_the_rollout():
    bad = engine.rollout("school", "wifi7", 160, set())
    assert bad["alerts"] and bad["waves"][1]["state"].startswith("not released")
    good = engine.rollout("school", "wifi7", 160, engine.recommended("school", "wifi7", 160))
    assert good["complete"]


def test_api_paths():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    body = {"site": "clinic", "model": "wifi7", "width": 160}
    assert client.post("/api/plan", json=body).json()["access"]["roles"]
    assert client.post("/api/rollout", json=body).status_code == 200
    assert client.post("/api/plan", json={**body, "width": 20}).status_code == 422
    assert client.post("/api/plan", json={**body, "replace": ["nope"]}).status_code == 422
    assert client.post("/api/probe", json={"site": "clinic", "source": "guest", "target": "nope"}).status_code == 422
    assert client.post("/api/summary", json=body).json()["source"] == "template"


def test_model_reply_with_an_invented_number_is_dropped(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")

    def reply(text):
        payload = json.dumps({"choices": [{"message": {"content": text}}], "x_tier": "t"}).encode()
        monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: io.BytesIO(payload))
        return llm.summarize("Design: 12 access points.", "template", "v")

    assert reply("You need 99 access points.")["source"] == "template"
    assert reply("You need 12 access points.")["source"] == "model"


def test_reply_that_disagrees_with_the_switch_check_is_dropped():
    changed = ["sw-idf-a"]
    assert llm.contradicts("The upgrade works on their current switches, but replace sw-idf-a.", changed)
    assert llm.contradicts("Some switches need to change.", changed)
    assert not llm.contradicts("The current switches are not enough, so replace sw-idf-a.", changed)
    assert not llm.contradicts("It works on the existing switches.", [])
