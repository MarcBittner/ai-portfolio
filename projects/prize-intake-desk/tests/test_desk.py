from fastapi.testclient import TestClient

from prizedesk.api import app

client = TestClient(app)


def get(visitor, sid):
    desk = client.get("/api/desk", headers={"x-visitor-id": visitor}).json()
    return next(s for s in desk["submissions"] if s["id"] == sid)


def states(sub):
    return {f["rule"]: f["state"] for f in sub["findings"]}


def edit(visitor, sid, **change):
    sub = get(visitor, sid)
    body = {k: sub[k] for k in ("lead", "members", "litres", "kwh", "days", "summary")} | change
    return client.put(f"/api/submissions/{sid}", json=body, headers={"x-visitor-id": visitor}).json()


def score(visitor, sid, note="", **over):
    body = {s["key"]: s["score"] for s in get(visitor, sid)["suggested"]} | over | {"note": note}
    return client.post(f"/api/submissions/{sid}/score", json=body, headers={"x-visitor-id": visitor})


def test_prescreen_finds_each_kind_of_fault():
    assert set(states(get("a", "S-101")).values()) == {"pass"}
    assert states(get("a", "S-102"))["R3"] == "fail"
    assert states(get("a", "S-103"))["R4"] == "fail"
    assert states(edit("a", "S-101", days=10))["R4"] == "fail"
    assert states(edit("b", "S-101", litres=900))["R2"] == "check"


def test_assistant_cites_a_rule_or_hands_over():
    hit = client.post("/api/ask", json={"question": "What is the energy limit?"}).json()
    assert hit["answered"] and hit["rule"] == "R3"
    assert not client.post("/api/ask", json={"question": "Who pays for travel?"}).json()["answered"]


def test_judge_needs_a_note_to_differ_and_cannot_score_recused_or_failed():
    low = {"evidence": 1}
    assert score("c", "S-101", **low).status_code == 409
    assert score("c", "S-101", note="Site logs were not attached.", **low).json()["final"]["evidence"] == 1
    assert "recused" in score("c", "S-102").json()["detail"]
    assert "fails a rule" in score("c", "S-103").json()["detail"]


def test_matching_blocks_ties_and_full_mentors():
    mentors = {m["name"]: m["blocked"] for m in get("d", "S-102")["mentors"]}
    assert "Tied" in mentors["Carlos Ibarra"] and "No open place" in mentors["Hanne Solberg"]
    assert get("d", "S-102")["mentors"][0]["blocked"] == ""
