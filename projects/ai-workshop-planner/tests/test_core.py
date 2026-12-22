from fastapi.testclient import TestClient

from workshop import core, data
from workshop.api import app

client = TestClient(app)


def test_rank_orders_by_value_and_holds_personal_data_last():
    ranked = core.rank(data.USE_CASES)
    assert ranked[-1]["gate"] == "hold"
    open_cases = [u["priority"] for u in ranked if u["gate"] != "hold"]
    assert open_cases == sorted(open_cases, reverse=True)


def test_every_audience_agenda_fills_its_length():
    for audience, spec in data.AUDIENCES.items():
        kit = core.build_kit(data.USE_CASES[0], audience, "copilot")
        assert sum(s["minutes"] for s in kit["agenda"]) == spec["minutes"]
        assert "Microsoft Copilot" in kit["handout"]


def test_practice_prompt_passes_its_own_checker():
    for uc in data.USE_CASES:
        r = core.check_prompt(core.practice_prompt(uc))
        assert r["score"] == 5 and not r["findings"]


def test_sample_prompt_is_stopped_and_redacted():
    r = core.check_prompt(data.SAMPLE_PROMPT)
    assert r["verdict"].startswith("Stop")
    assert "4111" not in r["redacted"] and "@" not in r["redacted"] and "$" not in r["redacted"]


def test_follow_up_rules():
    by_team = {t["team"]: core.follow_up(t)["status"] for t in data.TEAMS}
    assert by_team == {"Sales": "On track", "Finance": "Accuracy risk", "Customer service": "Dropping off", "Operations": "Unsure"}


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    s = client.get("/api/sample").json()
    assert client.post("/api/rank", json={"use_cases": s["use_cases"]}).status_code == 200
    assert client.post("/api/kit", json={"use_case": s["use_cases"][0], "audience": "executive", "tool": "claude"}).status_code == 200
    assert client.post("/api/check-prompt", json={"text": ""}).status_code == 422
    assert "AI workshop planner" in client.get("/").text
