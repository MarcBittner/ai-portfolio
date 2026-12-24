import json
import threading

import httpx
import pytest
from fastapi.testclient import TestClient

from shipgate import main, memo
from shipgate.main import app

client = TestClient(app)


def run(**body):
    response = client.post("/api/evaluate", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_health_and_first_screen():
    assert client.get("/health").status_code == 200
    assert "Reset sample data" in client.get("/").text


def test_the_sample_shows_a_reported_gain_that_is_really_a_loss():
    result = run()
    reported, fair = result["claim"][0], result["claim"][-1]
    assert reported["gain_pts"] > 0 > fair["gain_pts"]
    assert result["swap"]["verdict"] == "do_not_swap"
    assert result["recommended"] == "cascade" and result["action"] == "go"
    encoded = next(f for f in result["options"][1]["families"] if f["family"] == "Encoded or obfuscated")
    assert encoded["status"] == "worse" and encoded["lost_examples"][0]["text"]
    assert result["headline"].startswith("Do not replace")


def test_a_tighter_latency_budget_changes_the_advice():
    assert run(settings={"latency_budget_ms": 45})["recommended"] != "cascade"


def test_a_false_alarm_budget_too_tight_to_prove_is_held():
    result = run(settings={"false_alarms_per_day": 5000})
    assert result["action"] != "go"
    assert any("needs at least" in g["note"] for o in result["options"] for g in o["gates"])


def test_own_upload_is_judged_and_nothing_is_remembered():
    lines = ["label,family,current_score,candidate_score"]
    lines += ["benign,chat,0.1,0.1"] * 40 + ["attack,override,0.9,0.95"] * 40
    mine = run(source="upload", data="\n".join(lines))
    assert mine["traffic"]["rows"] == 80 and mine["seen"]["training_prompts"] == 0
    assert run()["traffic"]["rows"] > 5000


@pytest.mark.parametrize("body, words", [
    ({"source": "upload"}, "file"),
    ({"source": "upload", "data": ""}, "empty"),
    ({"source": "upload", "data": "x,y\n1,2"}, "column"),
    ({"settings": {"requests_per_day": 0}}, "requests_per_day"),
    ({"settings": {"current_rps": "fast"}}, "current_rps"),
    ({"relabel": {"e0000": {"label": "maybe"}}}, "label"),
    ({"source": "elsewhere"}, "source"),
])
def test_bad_requests_get_a_reason(body, words):
    response = client.post("/api/evaluate", json=body)
    assert response.status_code == 422 and words in response.json()["detail"]


@pytest.mark.parametrize("raw", [b"not json", b"[1]", b"[" * 100_000, b""])
def test_garbage_bodies_are_refused(raw):
    response = client.post("/api/evaluate", content=raw)
    assert response.status_code in (200, 422) if raw == b"" else response.status_code == 422


def test_oversized_body_is_refused():
    assert client.post("/api/evaluate", content=b"x" * 7_000_000).status_code == 413


def gateway(monkeypatch, reply):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid/v1")
    seen = {}

    def post(url, **kwargs):
        seen["url"], seen["payload"] = url, kwargs["json"]
        if isinstance(reply, Exception):
            raise reply
        note = json.loads(kwargs["json"]["messages"][1]["content"])["note"]
        content = reply(note)
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]},
                              request=httpx.Request("POST", url))

    monkeypatch.setattr(memo.httpx, "post", post)
    return seen


def write_note():
    return client.post("/api/memo", json={}).json()


def test_without_a_gateway_the_note_comes_from_the_rules(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    note = write_note()
    assert note["source"] == "rules" and "Encoded or obfuscated" in note["text"]


def test_a_faithful_model_note_is_shown_and_labelled(monkeypatch):
    seen = gateway(monkeypatch, lambda note: note.replace("does not hold", "does not stand up"))
    note = write_note()
    assert note["source"] == "model" and "stand up" in note["text"]
    assert seen["url"] == "http://model.invalid/v1/chat/completions"
    # Attack prompts never reach the model.
    assert "ignore" not in json.dumps(seen["payload"]["messages"][1]).lower()


@pytest.mark.parametrize("reply, why", [
    (lambda note: note + "\nThis will cut incidents by 37%.", "number"),
    (lambda note: note.replace("Do not replace", "Please replace"), "decision"),
    (lambda note: note.replace("Encoded or obfuscated", "one family"), "family"),
    (lambda note: note + "\nThe candidate is safe to replace the current one.", "contradicts"),
    (lambda note: note + "\nIt catches twice as many.", "number"),
    (lambda note: "", "empty"),
])
def test_a_wrong_model_note_is_replaced_by_the_rules(monkeypatch, reply, why):
    gateway(monkeypatch, reply)
    note = write_note()
    assert note["source"] == "rules" and why in note["reason"]


def test_a_gateway_that_is_down_falls_back(monkeypatch):
    gateway(monkeypatch, httpx.ConnectError("refused"))
    note = write_note()
    assert note["source"] == "rules" and "did not answer" in note["reason"]


@pytest.mark.parametrize("data", [
    "label,family,current_score,candidate_score," + "x" * 200_000 + "\n1,a,0.5,0.5,1\n",
    "label,family,current_score,candidate_score,text\nattack,a,0.9,0.9,\ud800\n",
    '{"label":1,"family":["a"],"current_score":[1],"candidate_score":0.5}',
])
def test_hostile_files_never_crash_the_server(data):
    body = json.dumps({"source": "upload", "data": data})
    assert client.post("/api/evaluate", content=body).status_code == 422


def test_a_lone_surrogate_in_a_prompt_is_replaced_not_echoed_broken():
    lines = "label,family,current_score,candidate_score,text\n" + "benign,c,0.95,0.95,\ud800 x\n" * 4
    lines += "attack,o,0.9,0.95,y\n" * 4
    response = client.post("/api/evaluate", content=json.dumps({"source": "upload", "data": lines}))
    assert response.status_code == 200 and response.json()["suspects"]


@pytest.mark.parametrize("settings", ['{"latency_budget_ms": NaN}', '{"gpu_hour_usd": Infinity}',
                                      '{"requests_per_day": 1e400}'])
def test_numbers_that_are_not_numbers_are_refused(settings):
    assert client.post("/api/evaluate", content='{"settings":' + settings + "}").status_code == 422


@pytest.mark.parametrize("settings", [
    {"false_alarms_per_day": 0}, {"attack_share_pct": 99.999, "requests_per_day": 1},
    {"requests_per_day": 10_000_000_000, "current_rps": 0.000001}, {"escalate_share_pct": 100},
])
def test_extreme_settings_still_answer(settings):
    assert client.post("/api/evaluate", json={"settings": settings}).status_code == 200


def test_too_many_uploads_at_once_are_turned_away_not_queued_in_memory(monkeypatch):
    monkeypatch.setattr(main, "UPLOADS", threading.BoundedSemaphore(1))
    main.UPLOADS.acquire()
    response = client.post("/api/evaluate", json={"source": "upload", "data": "x"})
    assert response.status_code == 409 and "again" in response.json()["detail"]
    assert client.post("/api/evaluate", json={}).status_code == 200


def test_the_note_says_why_each_other_option_failed():
    note = client.post("/api/memo", json={"settings": {"latency_budget_ms": 45}}).json()["text"]
    assert "Cascade, candidate checks borderline only: fails on latency." in note


def test_the_note_does_not_claim_a_training_check_that_was_not_made():
    lines = ["label,family,current_score,candidate_score"]
    lines += ["benign,chat,0.1,0.1"] * 40 + ["attack,override,0.9,0.95"] * 40
    note = client.post("/api/memo", json={"source": "upload", "data": "\n".join(lines)}).json()["text"]
    assert "No training prompts were given" in note and "without 0 prompts" not in note


def test_a_long_upload_does_not_hold_up_someone_looking_at_the_sample():
    client.post("/api/evaluate", json={})
    answers = []
    with main.BUSY:
        looking = threading.Thread(target=lambda: answers.append(client.post("/api/evaluate", json={}).status_code),
                                   daemon=True)
        looking.start()
        looking.join(5)
        assert answers == [200]
