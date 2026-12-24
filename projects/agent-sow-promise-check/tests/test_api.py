from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from sowcheck import ai, rules, samples
from sowcheck.main import app

client = TestClient(app)


def utility():
    return client.get("/api/samples").json()["utility"]


def test_health_page_and_check():
    assert client.get("/health").status_code == 200
    assert "Statement of work" in client.get("/").text
    assert client.post("/api/check", json=utility()).json()["verdict"] == "stop"


def test_bad_input_is_explained_and_never_crashes():
    bad = utility()
    bad["steps"][0]["volume"] = -1
    r = client.post("/api/check", json=bad)
    assert r.status_code == 422 and "volume" in r.json()["detail"]
    for payload in [{}, {**utility(), "steps": []}, {**utility(), "sow": "x" * 12_001},
                    {**utility(), "fee": "lots"}, {**utility(), "team": 0}]:
        assert client.post("/api/check", json=payload).status_code == 422
    headers = {"content-type": "application/json"}
    assert client.post("/api/check", content=b"not json", headers=headers).status_code == 422
    dup = utility()
    dup["steps"][1]["id"] = dup["steps"][0]["id"]
    assert client.post("/api/check", json=dup).status_code == 422
    for sow in ["", "....", "\n\n", "<script>alert(1)</script>", "100% " * 300]:
        assert client.post("/api/check", json={**utility(), "sow": sow}).status_code == 200


def test_two_visitors_do_not_share_edits():
    changed = {**utility(), "sow": "The client will test acceptance."}
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda p: client.post("/api/check", json=p).json()["blockers"], [utility(), changed] * 10))
    assert len(set(got[0::2])) == 1 and len(set(got[1::2])) == 1 and got[0] != got[1]


def test_without_a_model_the_rule_draft_is_given_and_passes_the_checker(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = client.post("/api/draft", json=utility()).json()
    assert out["source"].startswith("Rule-based")
    d = samples.SAMPLES["utility"]
    assert rules.check(d.model_copy(update={"sow": out["text"]}))["promise_blockers"] == 0


def test_model_draft_that_overpromises_is_rejected():
    d = samples.SAMPLES["utility"]
    out = ai.draft(d, chat=lambda *a: ("The agent releases payments without human review.", "m"))
    assert out["source"].startswith("Rule-based") and "rejected" in out["checked"]
    out = ai.draft(d, chat=lambda *a: ("The client will pay 77 dollars. Acceptance follows.", "m"))
    assert "77" in out["checked"]
    good = ai.rule_draft(d)
    assert ai.draft(d, chat=lambda *a: (good, "m"))["source"] == "m"


def test_model_that_is_down_or_times_out_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/draft", json=utility())
    assert r.status_code == 200 and r.json()["checked"] .startswith("The model did not answer")
