from fastapi.testclient import TestClient

from enablab import lab, ladder, patterns
from enablab.api import app

client = TestClient(app)


def test_ladder_counts_unbroken_steps_and_names_the_gap():
    a = ladder.assess({"code": [True, True, False, True], "work": [False] * 4, "cowork": [True] * 4, "platform": [True, False, False, False]})
    code = next(s for s in a["surfaces"] if s["surface"] == "code")
    assert code["steps_done"] == 2 and code["next_step"].startswith("Writes the failing test")
    assert code["skipped_ahead"] == [ladder.SURFACES["code"]["skills"][3]]
    assert a["start_with"] == ladder.SURFACES["work"]["lab"]
    assert next(s for s in a["surfaces"] if s["surface"] == "cowork")["lab"] is None


def test_wrong_answer_count_is_rejected():
    assert client.post("/api/assess", json={"answers": {"code": [True]}}).status_code == 422


def test_weak_claude_md_fails_and_strong_passes():
    assert lab.grade(lab.WEAK)["grade"] == "not usable yet"
    strong = lab.grade(lab.STRONG)
    assert strong["score"] == 100 and strong["grade"] == "ready to share"


def test_secret_value_in_file_is_penalised():
    r = lab.grade(lab.STRONG + "\nAPI key: sk-abcdefghijklmnopqrstuvwx\n")
    assert r["score"] == 60 and r["penalties"] and r["grade"] == "needs work"


def test_oversized_file_is_refused():
    assert client.post("/api/lab/grade", json={"text": "x" * 20_500}).status_code in (413, 422)


def test_only_proven_patterns_enter_the_methodology():
    s = {r["pattern"]: r for r in patterns.Library().summary()}
    assert s["shared-claude-md"]["status"] == "methodology"
    assert s["pr-review-agent"]["status"] == "needs more engagements"
    assert s["legacy-modernisation-agent"]["status"] == "needs more engagements"
    md = patterns.Library().methodology()
    assert "shared-claude-md" in md and "pr-review-agent" not in md


def test_a_third_pr_review_result_changes_the_decision():
    lib = patterns.Library()
    lib.add(patterns.Engagement("pr-review-agent", "retail bank", "failed", 5))
    row = next(r for r in lib.summary() if r["pattern"] == "pr-review-agent")
    assert row["status"] == "fix before reuse"


def test_bad_engagement_is_rejected():
    body = {"pattern": "x-pattern", "sector": "bank", "outcome": "great", "weeks_to_first_value": 2}
    assert client.post("/api/patterns/engagement", json=body).status_code == 422


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Claude Code enablement lab" in client.get("/").text
