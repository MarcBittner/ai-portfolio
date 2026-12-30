from fastapi.testclient import TestClient

from router.api import app
from router.engine import route
from router.evaluate import evaluate
from router.world import SCENARIOS

client = TestClient(app)


def one(name):
    incidents = route(SCENARIOS[name]["alerts"])
    assert len(incidents) == 1
    return incidents[0]


def test_samples_route_to_the_source_not_the_loudest_service():
    assert (one("storage")["suspect"], one("storage")["decision"]) == ("storage-volume", "route")
    assert one("storage")["first_alert_team"] == "Web"
    assert one("release")["suspect"] == "checkout-api"
    assert one("edge")["suspect"] == "edge-proxy"


def test_thin_evidence_goes_to_a_person_with_no_fix():
    inc = one("unclear")
    assert inc["decision"] == "ask" and inc["fix"] is None


def test_unrelated_alerts_stay_apart():
    assert len(route("email-worker: smtp send failure\nedge-proxy: tls errors")) == 2


def test_a_fix_runs_only_on_approval_of_what_was_shown():
    text = SCENARIOS["storage"]["alerts"]
    body = {"alerts": text, "fingerprint": one("storage")["fingerprint"], "approved_by": ""}
    assert client.post("/api/run", json=body).status_code == 422
    body["approved_by"] = "Sam"
    assert client.post("/api/run", json=body).json()["runbook"] == "RB-04"
    body["alerts"] = SCENARIOS["release"]["alerts"]
    assert client.post("/api/run", json=body).status_code == 422


def test_bad_line_names_the_line():
    r = client.post("/api/route", json={"alerts": "login: x\nnope: y"})
    assert r.status_code == 422 and "line 2" in r.json()["detail"]


def test_raising_the_bar_asks_more_and_is_wrong_less():
    low, high = evaluate(0.3), evaluate(0.85)
    assert high["routed_alone"] < low["routed_alone"]
    assert high["routed_alone_right"] / high["routed_alone"] >= low["routed_alone_right"] / low["routed_alone"]
    assert low["desk_first_guess_right"] > low["first_alert_right"]
