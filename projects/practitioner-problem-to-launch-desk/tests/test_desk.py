import pytest
from rest_framework.test import APIClient

from core import analysis
from core.data import INTERVIEWS


def problems():
    return {p["key"]: p for p in analysis.extract(INTERVIEWS)}


def test_labs_raised_by_all_three_and_hours_parsed():
    p = problems()["labs"]
    assert p["mentions"] == 3 and p["share"] == 1.0
    assert p["hours_week"] == pytest.approx(4.5)


def test_ranked_by_share_then_hours():
    ranked = analysis.extract(INTERVIEWS)
    assert [p["share"] for p in ranked] == sorted((p["share"] for p in ranked), reverse=True)
    assert ranked[0]["key"] == "labs"


def test_build_when_widely_raised_and_pays_back():
    assert analysis.score(problems()["labs"])["verdict"] == "build"


def test_skip_when_price_exceeds_value():
    s = analysis.score(problems()["intake"], price=400)
    assert s["verdict"] == "skip" and any("quarter" in r for r in s["reasons"])


def test_single_mention_is_not_built():
    assert problems()["billing"]["mentions"] == 1
    assert analysis.score(problems()["billing"])["verdict"] == "skip"


def test_skip_brief_builds_nothing():
    assert analysis.brief("labs", "skip")["design_details"] == []


@pytest.mark.django_db
def test_api_flow_and_log():
    c = APIClient()
    assert c.get("/health").json() == {"status": "ok"}
    ex = c.post("/api/extract", {}, format="json").json()
    lab = next(p for p in ex["problems"] if p["key"] == "labs")
    assert c.post("/api/score", {"problem": lab, "price": 0}, format="json").status_code == 400
    assert c.post("/api/score", {"problem": lab}, format="json").json()["verdict"] == "build"
    bad = c.post("/api/log", {"session": "s", "problem": "labs", "observation": " ", "decision": "keep"}, format="json")
    assert bad.status_code == 400
    ok = c.post("/api/log", {"session": "s", "problem": "labs", "observation": "7 of 10 unedited", "decision": "keep"}, format="json")
    assert ok.json()[0]["observation"] == "7 of 10 unedited"
    assert c.get("/api/log?session=other").json() == []
