from fastapi.testclient import TestClient

from brief_plan.api import app
from brief_plan.brief import build_plan
from brief_plan.review import review
from brief_plan.samples import BRIEF, CODE

c = TestClient(app)


def test_plan_extracts_requirements_and_questions():
    p = build_plan(BRIEF)
    assert len(p["requirements"]) >= 6
    triggers = {q["trigger"] for q in p["questions"]}
    assert {"fast", "etc"} <= triggers
    assert any(a["method"] == "POST" and a["path"] == "/visits" for a in p["api"]) or any(a["method"] == "POST" for a in p["api"])
    assert p["effort"]["dev_days_high"] > p["effort"]["dev_days_low"]


def test_nfr_classified():
    p = build_plan("The system should be fast and secure under heavy use by everyone.")
    assert p["requirements"][0]["kind"] == "non-functional"


def test_every_functional_requirement_has_authz_test():
    p = build_plan(BRIEF)
    funcs = {r["id"] for r in p["requirements"] if r["kind"] == "functional"}
    refused = {t["req"] for t in p["acceptance"] if "403" in t["then"]}
    assert funcs == refused


def test_review_finds_planted_defects():
    r = review(CODE)
    rules = {f["rule"] for f in r["findings"]}
    assert {"sql-concat", "query-in-loop", "mutable-default", "bare-except", "no-timeout", "secret", "print"} <= rules
    assert r["summary"]["high"] >= 2 and r["architecture"]


def test_review_clean_code_and_syntax_error():
    assert review("def add(a: int, b: int) -> int:\n    return a + b\n")["findings"] == []
    assert "error" in review("def (:")


def test_api():
    assert c.get("/health").status_code == 200
    assert "Client brief" in c.get("/").text
    assert c.post("/api/plan", json={"brief": BRIEF}).json()["requirements"]
    assert c.post("/api/review", json={"code": CODE}).json()["findings"]
    assert c.post("/api/plan", json={"brief": "x"}).status_code == 422
