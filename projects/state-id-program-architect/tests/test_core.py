import pytest
from fastapi.testclient import TestClient

from program_architect import data, explain, intake, llm, rules
from program_architect.api import app
from program_architect.evaluate import run

c = TestClient(app)


def post(path, **body):
    return c.post(path, json=body)


def test_baselines_fail_and_recommendations_meet_every_requirement():
    for cid, cust in data.CUSTOMERS.items():
        assert rules.evaluate(cid, cust["baseline"])["ready"] is False
        res = rules.recommend(cid)["result"]
        assert not [f for f in res["failed"] if f not in ("budget", "schedule")]


def test_each_customer_tells_a_different_story():
    mv = rules.recommend("motor-vehicles")
    assert mv["result"]["failed"] == ["schedule"] and mv["result"]["schedule"]["total_weeks"] == 42
    ba = rules.recommend("benefits-agency")
    assert ba["result"]["failed"] == ["budget"] and ba["tradeoffs"][0]["budget_gap"] == 90_000
    assert rules.recommend("licensing-board")["result"]["ready"] is True


def test_competitive_bid_adds_weeks():
    d = dict(data.CUSTOMERS["motor-vehicles"]["baseline"], wallet="state_app")
    phases = rules.schedule(d)["phases"]
    assert phases[2]["bids"] == ["wallet"] and phases[2]["weeks"] == 16 + data.BID_WEEKS


def test_decisions_validated():
    assert not rules.valid_decisions({"format": "mdoc"})
    bad = dict(data.CUSTOMERS["motor-vehicles"]["baseline"], keys="quantum")
    assert not rules.valid_decisions(bad)
    assert post("/api/check", customer="motor-vehicles", decisions=bad).status_code == 400
    assert post("/api/check", customer="nobody").status_code == 404
    assert post("/api/check", customer="motor-vehicles", extra=["x"]).status_code == 400


def test_extra_requirement_added_from_policy_text():
    base = rules.evaluate("licensing-board", rules.recommend("licensing-board")["decisions"])
    more = rules.evaluate("licensing-board", rules.recommend("licensing-board")["decisions"], ["access"])
    assert base["ready"] and not more["ready"] and "access" in more["failed"]


def test_intake_keywords_and_model_list_check(monkeypatch):
    assert intake.intake("No tracking of residents.", False)["matches"] == ["privacy"]
    assert intake.intake("Quarterly reports are due.", False)["matches"] == []
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("hsm", "free", "m"))
    r = intake.intake("Quarterly reports are due.", True)
    assert r["matches"] == ["hsm"] and "checked against the list" in r["source"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("everything", "free", "m"))
    assert intake.intake("Quarterly reports are due.", True)["matches"] == []


def test_model_wording_rejected_when_it_invents_a_number(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    cid = "benefits-agency"
    res = rules.evaluate(cid, data.CUSTOMERS[cid]["baseline"])
    rec = rules.recommend(cid)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("It costs 9999 dollars.", "free", "m"))
    assert explain.brief(cid, res, rec, True)["source"].startswith("offline rules (model output rejected")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Needs more money first.", "fallback", "small model"))
    assert explain.brief(cid, res, rec, True)["source"] == "small model"


def test_limit_reached_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", boom)
    assert "limit reached" in explain.answer("replace", "motor-vehicles",
        data.CUSTOMERS["motor-vehicles"]["baseline"], {}, {}, True)["source"]


def test_topic_matching():
    assert explain.topic_for("Why not replace the mainframe?") == "replace"
    assert explain.topic_for("what do we tell the legislature") == "privacy"
    assert explain.topic_for("zzz") is None


@pytest.mark.parametrize("q", list(explain.QUESTIONS))
def test_every_guided_question_answers_for_every_customer(q):
    for cid in data.CUSTOMERS:
        r = post("/api/ask", customer=cid, question=q).json()
        assert r["topic"] == q and r["answer"]["text"]


def test_api_flow():
    assert c.get("/health").json()["ok"] is True
    assert "state-id-program-architect" in c.get("/").text
    d = c.get("/api/customers").json()
    assert [x["id"] for x in d["customers"]] == list(data.CUSTOMERS)
    r = post("/api/recommend", customer="motor-vehicles").json()
    assert r["result"]["cost"] == 1_120_000
    b = post("/api/brief", customer="motor-vehicles").json()
    assert b["brief"]["source"].startswith("offline rules") and "1,150,000" in b["brief"]["text"]
    assert post("/api/ask", customer="motor-vehicles", question="zzz").json()["topic"] is None
    assert post("/api/intake", text="No tracking of residents.").json()["named"][0]["id"] == "privacy"


def test_eval_passes():
    r = run()
    assert r["passed"], [x for x in r["case_rows"] if not x["ok"]]
