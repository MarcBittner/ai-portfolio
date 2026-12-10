from fastapi.testclient import TestClient

from fleet import diagnose, domain, llm
from fleet.api import app

client = TestClient(app)


def test_each_fault_is_traced_to_its_layer():
    expected = {"harbor-07": "motor", "museum-04": "bus", "tower-12": "controller", "arena-09": "certificate", "hotel-01": "client_network", "campus-03": "data_feed"}
    assert {i["controller"]: domain.rule_layer(domain.BY_ID[i["controller"]]) for i in domain.incidents()} == expected


def test_one_controller_offline_is_not_blamed_on_the_venue():
    c = {**domain.BY_ID["harbor-01"], "tunnel_up": False}
    assert domain.rule_layer(c, [c if p["id"] == c["id"] else p for p in domain.FLEET]) == "controller"


def test_model_answer_that_passes_every_check_is_used(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": '{"layer":"bus","evidence":["E1","E2"],"recommendation":"Reseat the bus cable at motor 32."}', "label": "stub", "tier": "t"})
    r = diagnose.diagnose("museum-04")
    assert r["source"] == "model" and r["answer"]["layer"] == "bus"


def test_wrong_layer_invented_evidence_and_questions_are_rejected(monkeypatch):
    for text in (
        '{"layer":"motor","evidence":["E1"],"recommendation":"Replace the motor on the next visit."}',
        '{"layer":"bus","evidence":["E9"],"recommendation":"Reseat the bus cable at motor 32."}',
        '{"layer":"bus","evidence":["E1"],"recommendation":"Could we maybe check the cable first?"}',
    ):
        monkeypatch.setattr(llm, "chat", lambda *a, text=text, **k: {"text": text, "label": "stub", "tier": "t"})
        r = diagnose.diagnose("museum-04")
        assert r["source"] == "rules" and r["rejected"]["failed"] and all(c["ok"] for c in r["checks"])


def test_unreadable_reply_and_no_model_fall_back(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "no idea", "label": "stub", "tier": "t"})
    assert diagnose.diagnose("campus-03")["source"] == "rules"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: None)
    assert "No model answered" in diagnose.diagnose("campus-03")["note"]


def test_canary_holds_back_unsafe_controllers():
    picked = domain.canary()
    assert {c["hw"] for c in picked} == {"arm", "x86"}
    assert len({c["site"] for c in picked}) == len(picked)
    assert all(c["tunnel_up"] and not c["on_show"] and c["cert_days"] >= domain.CERT_MIN_FOR_UPDATE for c in picked)
    assert all(c["site"] != "hotel" for c in picked)


def test_bad_release_rolls_back_and_cannot_be_promoted():
    for stage in ("canary", "wave", "all"):
        r = domain.rollout("2.9.0", stage)
        assert r["status"] == "rolled_back" and r["updated"] == 0


def test_good_release_goes_out_in_three_steps():
    counts = [domain.rollout("2.8.1", s)["updated"] for s in ("canary", "wave", "all")]
    assert counts == sorted(counts) and counts[-1] == domain.rollout("2.8.1", "all")["eligible"] < len(domain.FLEET)


def test_api():
    assert client.get("/health").json()["ok"]
    assert client.get("/").status_code == 200
    b = client.get("/api/board").json()
    assert b["total"] == 240 and len(b["incidents"]) == 6
    assert client.get("/api/evidence/museum-04").status_code == 200
    assert client.get("/api/evidence/nope").status_code == 404
    assert client.post("/api/diagnose", json={"controller": "tower-12", "use_model": False}).json()["answer"]["layer"] == "controller"
    assert client.post("/api/rollout", json={"release": "9.9", "stage": "canary"}).status_code == 422
