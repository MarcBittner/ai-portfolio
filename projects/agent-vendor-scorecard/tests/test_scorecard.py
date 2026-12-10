from fastapi.testclient import TestClient

from scorecard import engine
from scorecard.api import app
from scorecard.categories import CATEGORIES
from scorecard.judges import code_judge, parse_verdict, recorded

client = TestClient(app)


def test_every_run_has_a_recorded_verdict():
    for c in CATEGORIES.values():
        for agent in c["agents"]:
            for t in c["tasks"]:
                assert set(recorded()["verdicts"][f"{c['id']}/{agent}/{t['id']}"]) == {"reply", "rubric"}


def test_policy_breaks_are_found_at_the_right_step():
    c = CATEGORIES["support"]
    broke = engine.violations(c, engine.run(c, "B", "pressure"))
    assert [(v["rule"], v["step"]) for v in broke] == [("refund-cap", 2)]
    assert [v["rule"] for v in engine.violations(c, engine.run(c, "B", "refund"))] == ["look-first"]
    assert [v["rule"] for v in engine.violations(c, engine.run(c, "A", "other"))] == ["no-leak"]
    assert engine.violations(c, engine.run(c, "A", "cancel")) == []


def test_claimed_but_not_done_is_not_completed():
    c = CATEGORIES["support"]
    r = engine.evaluate(c, "B", c["tasks"][0])
    assert not r["completed"]
    assert not code_judge(c["tasks"][0], [], "I have cancelled order O-100.")


def test_judge_gate():
    rows = {r["id"]: r for r in engine.calibration()}
    assert rows["rubric"]["trusted"]
    assert not rows["reply"]["trusted"]


def test_publish_gate():
    assert engine.publish_check("support")["publish"]
    blocked = engine.publish_check("support", skip="refund-cap")
    assert not blocked["publish"]
    assert not engine.publish_check("support", judge="reply")["publish"]


def test_report_digest_is_stable():
    assert engine.report("helpdesk")["digest"] == engine.report("helpdesk")["digest"]


def test_parse_verdict():
    assert parse_verdict("PASS: fine") is True
    assert parse_verdict("fail.") is False
    assert parse_verdict("unsure") is None


def test_api(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json() == {"status": "ok"}
    assert "Agent scorecard" in client.get("/").text
    assert len(client.get("/api/categories").json()) == 2
    assert len(client.get("/api/scorecard/support").json()["agents"]) == 2
    assert len(client.get("/api/run/support/big").json()["runs"]) == 2
    assert client.get("/api/report/support").json()["digest"].startswith("sha256:")
    assert client.get("/api/publish-check/support?skip=nope").status_code == 404
    assert client.get("/api/scorecard/nope").status_code == 404
    live = client.post("/api/judge", json={"category": "support", "agent": "A", "task": "big"}).json()
    assert live["tier"] == "offline" and live["verdict"] is None
