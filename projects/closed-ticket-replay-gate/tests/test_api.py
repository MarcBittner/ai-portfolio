import pytest
from fastapi.testclient import TestClient

from replaygate import main, sample

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def work(**changes):
    start = client.get("/api/sample").json()
    return {"data": {"kind": "sample"}, "map": start["map"], "answers": start["answers"],
            "settings": start["settings"]} | changes


def add_first(body, answer):
    got = client.post("/api/missed", json=body).json()["held"]
    body["map"]["steps"].append(next(c for c in got if c["of_answer"] == answer)["step"])


def mode(body, sid="s1"):
    return {p["id"]: p["mode"] for p in client.post("/api/replay", json=body).json()["paths"]}[sid]


def test_the_guided_path_from_failure_to_recovery():
    body = work()
    assert mode(body) == "approve"
    add_first(body, "Send password reset")
    add_first(body, "Send password reset")
    assert mode(body) == "alone"
    live = client.post("/api/live", json=body).json()
    assert [s["step"] for s in live["stops"]] == ["s1"]
    assert live["totals"]["wrong_sent"] < live["totals"]["wrong_without_stop"]
    body["data"]["with_live"] = True
    assert mode(body) == "approve"
    got = client.post("/api/missed", json=body).json()["held"][0]
    assert got["step"]["when"][0]["words"] == ["code"] and got["step"]["answer"] == "Reset two-step sign-in"
    body["map"]["steps"].append(got["step"])
    assert mode(body) == "alone"


def test_a_tighter_limit_changes_the_advice():
    body = work()
    assert mode(body, "s2") == "alone"
    body["settings"]["information_limit"] = 1
    assert mode(body, "s2") == "approve"


def test_own_file_with_a_bot_from_open_to_exception():
    text = client.get("/api/bot-example").json()["csv"]
    opened = client.post("/api/open", json={"csv": text}).json()
    assert "bot_answer" in opened["arrival"]
    body = {"data": {"kind": "own", "csv": text, "arrival": opened["arrival"]}, "map": opened["map"],
            "answers": opened["answers"], "settings": opened["settings"]}
    got = client.post("/api/missed", json=body).json()["held"]
    assert len(got) == 1 and got[0]["step"]["when"][0]["value"] == "consortium"
    assert client.post("/api/live", json=body).json()["totals"]["tickets"] > 0


def test_the_sample_can_be_opened_as_an_own_file_and_gives_the_same_replay():
    text = client.get("/api/sample-tickets").json()["csv"]
    opened = client.post("/api/open", json={"csv": text}).json()
    assert opened["tickets"] == len(sample.closed()) and "closing_tag" in opened["after_reply"]
    own = work(data={"kind": "own", "csv": text, "arrival": opened["arrival"]})
    a, b = (client.post("/api/replay", json=x).json() for x in (own, work()))
    assert [(p["checked"], p["wrong"], p["mode"]) for p in a["paths"]] == [
        (p["checked"], p["wrong"], p["mode"]) for p in b["paths"]]


def try_it(example, **changes):
    e = client.get("/api/sample").json()["examples"][example]
    return client.post("/api/try", json=work() | {"message": e["message"], "fields": e["fields"]} | changes).json()


def test_try_masks_the_customer_before_anything_leaves():
    got = try_it(1)
    for secret in ("omar", "Haddad", "7946"):
        assert secret not in got["masked"]
    assert set(got["found"]) == {"name", "email", "phone"}


def test_patient_data_is_never_offered_to_the_model(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(main.draft, "gateway", lambda *a: pytest.fail("the model was asked"))
    got = try_it(2)
    assert got["model"]["allowed"] is False and "patient" in got["model"]["why"]
    assert got["mode"] == "person" and got["draft"] is None


def test_a_person_step_gets_no_draft():
    body = work()
    body["map"]["steps"][0]["answer"] = "Hand to a person"
    e = sample.EXAMPLES[0]
    got = client.post("/api/try", json=body | {"message": e["message"], "fields": e["fields"]}).json()
    assert got["mode"] == "person" and got["draft"] is None


def test_no_step_means_a_person():
    got = try_it(0, fields={"type": "Something else"})
    assert got["step"] is None and got["mode"] == "person"


@pytest.mark.parametrize("path,change,words", [
    ("replay", {"map": {"goal": "", "steps": []}}, "no step"),
    ("replay", {"data": {"kind": "own", "csv": "", "arrival": []}}, "empty"),
    ("replay", {"settings": {"information_limit": 90}}, "information limit"),
    ("open", {"csv": "a,b\n1,2"}, "message"),
    ("try", {"message": "", "fields": {}}, "message"),
])
def test_wrong_input_is_refused_in_words(path, change, words):
    r = client.post(f"/api/{path}", json=work() | change)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str) and words in r.json()["detail"]


def test_too_large_is_refused():
    r = client.post("/api/open", content=b"x" * (main.MAX_BODY + 1), headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_process_sheet_states_the_decision_and_the_evidence():
    body = work()
    add_first(body, "Send password reset")
    text = client.post("/api/sheet", json=body).json()["markdown"]
    for part in ("## Goal", "## Steps", "## Exceptions", "## Who sends", "## Data rules", "## Stop rule",
                 "Send institution login guide", "Checked means"):
        assert part in text


def test_health_and_pages():
    assert client.get("/health").status_code == 200
    assert "text/html" in client.get("/").headers["content-type"]
    assert client.get("/api/nope").status_code == 404
