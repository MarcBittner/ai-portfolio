import pytest
from fastapi.testclient import TestClient

from attack_path_platform import ai, data, evaluate, features, llm, platform
from attack_path_platform.web import app

client = TestClient(app)


def test_point_in_time_join_never_reads_the_future():
    events = [data.Event(1, 5, "alerts", 2), data.Event(1, 20, "alerts", 14)]
    ex = [data.Example(1, 10, 1)]
    assert features.join(events, ex)[0]["values"]["alerts"] == 2
    assert features.join(events, ex, point_in_time=False)[0]["values"]["alerts"] == 14


def test_gate_blocks_the_leaky_model_and_canary_rolls_it_back():
    reg = platform.world()["registry"]
    assert reg["v2"]["passed"] and not reg["v3"]["passed"]
    assert reg["v3"]["offline"]["auc"] > reg["v2"]["offline"]["auc"]
    assert platform.canary("v2")["decision"] == "promotable"
    assert platform.canary("v3")["decision"] == "rolled back"


@pytest.mark.parametrize(("name", "action"), [("quiet", "publish"), ("scanner", "quarantine"),
                                              ("collector", "quarantine"), ("cloud", "publish")])
def test_nightly_contracts(name, action):
    assert platform.nightly(name)["action"] == action


def test_eval_gate_passes():
    assert evaluate.run()["passed"]


def _reply(text):
    return lambda *a, **k: {"text": text, "tier": "fallback", "model": "m", "label": "small"}


def test_model_answer_with_a_wrong_citation_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", _reply('{"label": "database", "cite": "A9999"}'))
    out = ai.classify("jenkins with open script console")
    assert out["source"] == "neighbour vote" and "rejected" in out["model_note"]


def test_valid_model_answer_is_labelled_with_its_tier(monkeypatch):
    near = ai.classify("jenkins with open script console", use_model=False)["neighbours"][0]
    monkeypatch.setattr(llm, "chat",
                        _reply(f'{{"label": "{near["label"]}", "cite": "{near["id"]}"}}'))
    out = ai.classify("jenkins with open script console")
    assert out["source"] == "model" and out["tier"] == "fallback"


@pytest.mark.parametrize("reply", ['{"verdict": "real_shift", "change": "CHG-101"}',
                                   '{"verdict": "pipeline_fault", "change": "CHG-999"}',
                                   '{"verdict": "pipeline_fault", "change": "CHG-102"}',
                                   "not json"])
def test_triage_rejects_bad_model_output(monkeypatch, reply):
    monkeypatch.setattr(llm, "chat", _reply(reply))
    out = ai.triage("scanner")
    assert out["source"] == "rules" and out["verdict"] == "pipeline_fault"


def test_api(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["ok"]
    assert client.get("/").status_code == 200
    assert client.post("/api/classify", json={"text": "mongodb 27017 no auth"}).json()[
        "label"] == "database"
    assert client.post("/api/score", json={"values": {"max_cvss": 99}}).status_code == 422
    assert client.post("/api/canary", json={"candidate": "v9"}).status_code == 404
    assert client.get("/api/nightly/nope").status_code == 404
    values = {"hops": 2, "max_cvss": 9, "exposed_creds": 3, "mfa_coverage": 0,
              "crown_jewel": 1, "alerts": 1}
    assert client.post("/api/score", json={"values": values}).json()["score"] > 0.8
