from fastapi.testclient import TestClient

from poststep import flow, gate
from poststep.api import app

client = TestClient(app)
RUSHED = {"position": "before_points", "waits": True, "timeout_ms": 2000, "old_apps": "send", "once_per_receipt": False, "percent": 100}


def failed(**change):
    d = client.post("/api/replay", json=change).json()
    return d["verdict"], [c["name"] for c in d["checks"] if not c["ok"]]


def test_careful_plan_ships():
    assert failed() == ("SHIP", [])


def test_rushed_plan_rolls_back_and_names_every_fault():
    verdict, names = failed(**RUSHED)
    assert verdict == "ROLL BACK"
    assert names == ["Old apps keep working", "One reward per watch", "Points show as fast as before",
                     "People still reach their receipt", "Start small"]


def test_each_fault_alone_trips_its_own_check():
    verdict, names = failed(old_apps="send")
    assert verdict == "ROLL BACK" and names[0] == "Old apps keep working"
    assert failed(once_per_receipt=False) == ("ROLL BACK", ["One reward per watch"])
    assert failed(percent=50) == ("HOLD", ["Start small"])
    assert failed(waits=True, timeout_ms=2000)[0] == "HOLD"


def test_old_app_gets_no_video_card_and_a_repeat_pays_once():
    d = client.post("/api/screen", json={"platform": "ios", "version": "9.3"}).json()
    assert d["cards"] == ["points", "details", "offers"] and not d["blank"]
    assert client.post("/api/screen", json={}).json()["events"][-1] == "ignored          r-1001 already paid"


def test_wrong_input_names_the_field():
    r = client.post("/api/replay", json={"percent": 0})
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "percent"


def test_replay_is_repeatable():
    assert flow.scans(50) == flow.scans(50)
    assert gate.decide(flow.Change()) == gate.decide(flow.Change())


def test_page_and_health():
    assert client.get("/health").json()["status"] == "ok"
    assert "Post-scan step gate" in client.get("/").text
