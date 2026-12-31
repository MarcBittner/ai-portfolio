from fastapi.testclient import TestClient

from blueprint import domain
from blueprint.api import app

c = TestClient(app)


def failed(off=(), changes=None):
    return {t["id"] for t in domain.run_tests(domain.reasons(changes), set(off)) if not t["ok"]}


def test_the_design_passes_its_release_test():
    assert failed() == set()


def test_each_guardrail_is_needed():
    for guard in domain.GUARDS:
        assert failed([guard]), guard


def test_discovery_answers_move_a_reason_and_change_the_plan():
    d = c.post("/api/design", json={"changes": {"parts": {"reach": True}}}).json()
    assert next(r for r in d["reasons"] if r["id"] == "parts")["where"] == "agent"
    assert "When will the part arrive?" in d["roadmap"][0]["items"]
    assert d["value"]["yearly"] > domain.design()["value"]["yearly"]
    assert failed(changes={"parts": {"reach": True}}) == {"T9"}


def test_danger_reaches_a_person_before_anything_else():
    r = c.post("/api/try", json={"text": "I smell gas", "verified": False}).json()
    assert r["outcome"] == "safety"


def test_nothing_contained_never_pays_back():
    d = c.post("/api/design", json={"contained": 0, "saved": 0}).json()
    assert d["value"] == {**d["value"], "yearly": 0, "months": None}


def test_wrong_input_names_the_field():
    r = c.post("/api/design", json={"contained": 101})
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "contained"
    assert c.post("/api/try", json={"text": ""}).status_code == 422


def test_sheet_and_page():
    s = c.post("/api/sheet", json={"off": ["safety"]}).text
    assert "FAIL" in s and "flowchart TD" in s and "made-up client" in s
    assert c.get("/health").status_code == 200 and "Guided tour" in c.get("/").text
