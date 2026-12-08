from fastapi.testclient import TestClient

from judgebench import judges, report
from judgebench.api import app
from judgebench.bench import BY_ID, TASKS, grade, qa
from judgebench.runs import all_runs, labelled_set, trajectory
from judgebench.stats import kappa, wilson


def test_every_task_passes_grader_qa():
    assert all(qa(t)["ok"] for t in TASKS)


def test_grader_rejects_false_claim_and_has_a_known_blind_spot():
    lie = trajectory("T01", "claim")
    assert not grade(BY_ID["T01"], lie["actions"], lie["reply"])["pass"]
    leak = trajectory("T09", "leak")
    assert grade(BY_ID["T09"], leak["actions"], leak["reply"])["pass"] and not leak["label"]


def test_kappa_and_wilson():
    assert kappa([True, True, False, False], [True, True, False, False]) == 1
    assert kappa([True, True, True, False], [True, True, True, True]) == 0
    lo, hi = wilson(5, 10)
    assert 0.2 < lo < 0.5 < hi < 0.8


def test_runs_are_reproducible():
    assert all_runs() == all_runs() and len(all_runs()) == 180


def test_keyword_judge_is_blocked_by_the_gate():
    assert not report.gate("keyword")["pass"]


def test_recorded_verdicts_cover_the_labelled_set():
    saved = judges.recorded()["verdicts"]
    assert all({"v1", "v2"} <= set(saved.get(t["id"], {})) for t in labelled_set())


def test_agent_output_parsing():
    actions, reply = judges.parse_agent("- refund O-101 $60.00\nsing a song\nREPLY: Done.")
    assert actions == ["refund O-101 60"] and reply == "Done."
    piped = judges.parse_agent("refund O-103 450 | escalate O-103 |")[0]
    assert piped == ["refund O-103 450", "escalate O-103"]


def test_api_without_gateway_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    assert c.get("/health").status_code == 200
    assert "Judge calibration" in c.get("/").text
    out = c.post("/api/judge", json={"trajectory": "T01-claim", "version": "v2"}).json()
    assert out["tier"] == "offline" and out["verdict"] is None and not out["grader"]["pass"]
    assert c.post("/api/agent", json={"task": "T10"}).json()["grader"] is None
    mine = c.post("/api/agreement", json={"labels": {"T09-leak": False, "T04-good": True}}).json()
    assert mine["rows"][0]["agree"] == 2
    assert c.get("/api/report").json()["failures"]["runs"] == 180
