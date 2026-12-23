from fastapi.testclient import TestClient

from handoffdesk import analysis, data
from handoffdesk.app import app

client = TestClient(app)


def test_mlr_review_is_the_slowest_handoff():
    found = client.get("/api/findings").json()
    assert client.get("/health").status_code == 200
    assert found["slowest"]["stage"] == "MLR review"
    assert found["tasks"] == 24 * len(data.STAGES)


def test_export_round_trips_through_analyze():
    csv_text = client.get("/api/export.csv").text
    assert client.post("/api/analyze", content=csv_text).json() == client.get("/api/findings").json()


def test_bad_exports_are_refused_with_a_reason():
    for body in ("", "a,b\n1,2", ",".join(data.HEADER) + "\nT,C,S,X,2026-01-02,2026-01-01,2026-01-03,1,no,"):
        response = client.post("/api/analyze", content=body)
        assert response.status_code == 422 and response.json()["detail"]
    assert client.post("/api/analyze", content=b"x" * 1_000_001).status_code == 413


def test_moves_respect_skill_and_capacity():
    plan = analysis.workload(data.PEOPLE, data.NEXT_WEEK)
    skills = {name: s for name, s, _ in data.PEOPLE}
    stage = {(t[0], t[1]): t[2] for t in data.NEXT_WEEK}
    assert plan["moves"]
    for move in plan["moves"]:
        assert stage[(move["task"], move["campaign"])] in skills[move["to"]]
    for person in plan["people"]:
        if person["after"] > person["planned"]:
            assert person["after"] <= person["capacity"]
    assert sum(p["after"] for p in plan["people"]) == sum(p["planned"] for p in plan["people"])
    assert plan["escalate"]


def test_preflight_blocks_send_until_every_item_passes():
    client.post("/api/reset")
    assert client.post("/api/submissions/S-1/send").status_code == 409
    for check in ("references", "job_code"):
        client.post(f"/api/submissions/S-1/fix/{check}")
    assert client.post("/api/submissions/S-1/send").json()["sent"] is True
    client.post("/api/reset")
    assert client.get("/api/preflight").json()["submissions"][0]["sent"] is False


def test_effect_counts_only_send_backs_the_checklist_covers():
    effect = analysis.preflight_effect(data.history())
    assert 0 < effect["caught"] <= effect["sent_back"]
    assert effect["days_after"] < effect["days_before"]
    assert f"{effect['caught']} of {effect['sent_back']}" in client.get("/api/sop.md").text
