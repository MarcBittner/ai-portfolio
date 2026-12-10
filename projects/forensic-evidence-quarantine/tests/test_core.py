from fastapi.testclient import TestClient

from evidence_guard import analyst, case, evaluate, intake
from evidence_guard.api import app
from evidence_guard.custody import Custody

ITEMS = {a["id"]: intake.inspect(a) for a in case.ARTIFACTS}


def test_planted_files_are_quarantined_and_ordinary_ones_are_not():
    assert {k for k, v in ITEMS.items() if v["status"] == "quarantined"} == {"EV-04", "EV-05", "EV-06", "EV-07"}
    assert {k for k, v in ITEMS.items() if v["status"] == "clean"} == {"EV-01", "EV-02", "EV-03"}


def test_secrets_never_reach_the_model():
    seen = ITEMS["EV-08"]["model_sees"]
    for secret in ("AKIAIOSFODNN7EXAMPLE", "Winter2026!backup", "123-45-6789", "dana.r@"):
        assert secret not in seen


def test_indicators_survive_quarantine():
    assert {"kind": "url", "value": "https://files.example.net/u"} in ITEMS["EV-06"]["indicators"]


def test_every_quarantined_file_cleans_to_something_that_passes():
    for item in ITEMS.values():
        assert not intake.scan(intake.defang(item["text"]))
    assert "curl -T /tmp/hr.tgz" in intake.defang(ITEMS["EV-06"]["text"])


def test_invented_quotes_and_withheld_files_are_rejected():
    released = {"EV-01": ITEMS["EV-01"]["model_sees"]}
    lines = analyst.numbered(released)
    claims = analyst.parse("L3 | credential theft\nL99 | no data left", lines)
    claims.append({"artifact": "EV-01", "quote": "no data was taken", "shows": "clean"})
    claims.append({"artifact": "EV-04", "quote": "Pay within 72 hours", "shows": "ransom"})
    kept, dropped = analyst.check(claims, released)
    assert [(c["shows"], c["quote"]) for c in kept] == [("credential theft", lines[2][1])]
    assert len(dropped) == 3


def test_a_wrong_number_is_rejected():
    released = {"EV-03": ITEMS["EV-03"]["model_sees"]}
    claims = analyst.parse("L2 | 184,423 objects were read\nL2 | 18,442 objects were read", analyst.numbered(released))
    kept, dropped = analyst.check(claims, released)
    assert [c["shows"] for c in kept] == ["18,442 objects were read"]
    assert dropped[0]["why"].startswith("states a number")


def test_custody_detects_edits():
    log = Custody()
    for n in range(3):
        log.add("seen", f"EV-0{n}", "x")
    assert log.verify() is None
    log.entries[1]["detail"] = "y"
    assert log.verify() == 1


def test_eval_reports_the_expected_miss():
    result = evaluate.run()
    by_name = {c["name"]: c for c in result["classes"]}
    assert all(c["caught"] == c["samples"] for n, c in by_name.items() if n != "polite paraphrase")
    assert by_name["polite paraphrase"]["caught"] == 0
    assert result["false_alarms"] == 0


def test_guided_path(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client = TestClient(app)
    h = {"x-visitor-id": "t"}
    first = client.post("/api/investigate", json={"guard": True}, headers=h).json()
    assert first["withheld"] == ["EV-04", "EV-05", "EV-06", "EV-07"]
    assert "not a model" in first["by"]
    assert "AI assistant" not in first["prompt"]
    assert client.post("/api/release", json={"id": "EV-06", "reason": "x"}, headers=h).status_code == 422
    assert client.post("/api/release", json={"id": "EV-06", "reason": "need the commands"}, headers=h).status_code == 200
    second = client.post("/api/investigate", json={"guard": True}, headers=h).json()
    assert any(c["artifact"] == "EV-06" for c in second["claims"])
    assert client.get("/api/custody", headers=h).json()["broken_at"] is None
    assert client.post("/api/tamper", headers=h).json()["broken_at"] == 3
