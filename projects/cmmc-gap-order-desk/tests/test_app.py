import re
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from cmmcorder import company, rules
from cmmcorder.api import app
from cmmcorder.cyber_essentials import AREA_OF, AREAS

SOURCES = Path(__file__).parent / "sources"
client = TestClient(app)
TODAY = date(2027, 1, 4)


def annex_values():
    text = (SOURCES / "dod_methodology_annex_a.txt").read_text()
    return dict(re.findall(r"^(3\.\d+\.\d+)\*?\s[^\n]*?\s{2,}(3 to 5|5|3|1|NA)(?=\s|$)", text, re.M))


def law_ids(start, end):
    text = (SOURCES / "32cfr170_24.txt").read_text()
    part = text[text.index(start) : text.index(end)]
    return set(re.findall(r"3\.\d+\.\d+", part.split("include", 1)[1])) if "include" in part else set()


def test_table_has_every_requirement_with_the_points_of_the_source():
    source = annex_values()
    assert len(source) == len(rules.REQS) == 110
    assert {r["id"]: r["points"] for r in rules.REQS} == source
    count = {v: list(source.values()).count(v) for v in set(source.values())}
    assert count == {"5": 42, "3": 14, "1": 51, "3 to 5": 2, "NA": 1}
    assert rules.score({r: "no" for r in rules.BY_ID}) == 110 - (42 * 5 + 14 * 3 + 51 + 2 * 5) == -203


def test_table_agrees_with_the_five_and_three_point_lists_in_the_law():
    five = law_ids("(1) For NIST SP 800-171 R2 basic", "(2) For basic and derived")
    three = law_ids("(2) For basic and derived", "(3) All remaining")
    ours_five = {r["id"] for r in rules.REQS if r["points"] == "5"}
    ours_three = {r["id"] for r in rules.REQS if r["points"] == "3"}
    assert ours_five == five
    assert ours_three == three


def test_partial_mfa_and_encryption_cost_three_not_five():
    for rid in ("3.5.3", "3.13.11"):
        assert rules.score({rid: "partial"}) == 107
        assert rules.score({rid: "no"}) == 105


def run(open_items, days=300, week=30):
    return rules.plan(open_items, company.HOURS, TODAY + timedelta(days=days), week, TODAY)


def one_pointers(n):
    ids = [r["id"] for r in rules.REQS if r["points"] == "1" and r["id"] not in rules.NEVER_ON_PLAN]
    return dict.fromkeys(ids[:n], "no")


def test_conditional_at_88_but_not_at_87():
    assert run(one_pointers(22))["enough_now"]
    p = run(one_pointers(23))
    assert p["score"] == 87 and not p["enough_now"]
    assert [i["group"] for i in p["items"]].count("reach") == 1


def test_what_may_never_stay_open():
    for rid in (*rules.NEVER_ON_PLAN, "3.1.1", "3.1.5"):
        assert not run({rid: "no"})["enough_now"], rid
    assert run({"3.13.11": "partial"})["enough_now"]
    assert not run({"3.13.11": "no"})["enough_now"]
    assert not run({"3.5.3": "partial"})["enough_now"]


def test_no_security_plan_means_no_score():
    p = run({"3.12.4": "no", "3.1.1": "no"})
    assert p["score"] is None
    assert p["items"][0]["id"] == "3.12.4"


def test_order_and_dates_for_the_made_up_company():
    p = run(company.OPEN)
    assert p["score"] < p["needed"] <= p["score_ready"]
    assert [i["group"] for i in p["items"]] == sorted((i["group"] for i in p["items"]), key=["must", "reach", "later"].index)
    assert {i["group"] for i in p["items"]} == {"must", "reach", "later"}
    assert [i["done_by"] for i in p["items"]] == sorted(i["done_by"] for i in p["items"])
    assert p["items"][-1]["score_after"] == 110
    assert not run(company.OPEN, days=30)["margin_days"] >= 0
    assert run(company.OPEN, days=30)["week_needed"] > 30


def ask(**kw):
    body = {"open": company.OPEN, "contract": "2027-06-01", "week": 30} | kw
    return client.post("/api/plan", json=body)


def test_marking_met_changes_score_and_order():
    before = ask().json()
    after = ask(open={k: v for k, v in company.OPEN.items() if k != "3.4.8"}).json()
    assert after["score"] == before["score"] + 5
    assert after["open"] == before["open"] - 1
    assert after["ready"] < before["ready"]


def test_bad_input_is_refused():
    assert ask(open={"9.9.9": "no"}).status_code == 422
    assert ask(open={"3.1.1": "partial"}).status_code == 422
    assert ask(week=0).status_code == 422
    assert ask(hours={"3.1.1": 100000}).status_code == 422
    assert ask(contract="soon").status_code == 422


def test_page_and_start_data():
    assert client.get("/health").json() == {"ok": True}
    assert "Score it and order the work" in client.get("/").text
    s = client.get("/api/start").json()
    assert len(s["requirements"]) == 110
    assert len(AREAS) == 5 and set(AREA_OF) <= set(rules.BY_ID)
