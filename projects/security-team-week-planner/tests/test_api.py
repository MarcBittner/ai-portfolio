from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from weekplan.main import app

client = TestClient(app)


@pytest.fixture
def sample():
    return client.get("/api/sample").json()


def plan(setup, answers=()):
    r = client.post("/api/plan", json={"setup": setup, "answers": list(answers)})
    assert r.status_code == 200, r.text
    return r.json()


def no(item, give):
    return {"item": item, "give": give, "answer": "refused"}


def test_sample_tells_the_story_in_the_readme(sample):
    p = plan(sample)
    # By Tue 26 Jan: 11 working days, minus the holiday. Senior 11 x 0.8 = 8.8, the other 9 x 0.8 = 7.2.
    assert (p["pinch"]["needed"], p["pinch"]["available"], p["pinch"]["short"]) == (21, 16, 5)
    assert p["pinch"]["by"] == "2027-01-26"
    assert {(g["item"], g["give"]) for g in p["gives"]} == {("R3", "vendor"), ("R4", "light")}
    assert p["late_answers"] == ["R3"]  # the vendor answers Mon 25 Jan, promised Thu 21 Jan
    assert p["breaches"] == [] and [e["item"] for e in p["already_late"]] == ["F1"]
    assert len(p["as_they_come"]) == 6


def test_three_refusals_lead_to_a_red_line_and_an_escalation(sample):
    def asked(p):
        return {(g["item"], g["give"]) for g in p["gives"]}

    said = [no("R3", "vendor")]
    first = plan(sample, said)
    assert asked(first) == {("R1", "move_launch"), ("R3", "move_launch"), ("R4", "move_launch"), ("P1", "pause")}
    said.append(no("R3", "move_launch"))
    second = plan(sample, said)
    assert ("F2", "extend_fix") in asked(second) and second["breaches"] == []
    said.append(no("F2", "extend_fix"))
    last = plan(sample, said)["breaches"]
    assert [b["item"] for b in last] == ["R3"]
    closed = {r["give"]: r["kind"] for r in last[0]["ruled_out"]}
    assert closed == {"late_answer": "no_help", "light": "red_line", "vendor": "refused", "move_launch": "refused"}


def test_a_skill_on_the_right_person_removes_the_shortage(sample):
    sample["people"][2]["skills"].append("appsec")
    p = plan(sample)
    assert p["cost"] < 21
    assert "vendor" not in {g["give"] for g in p["gives"]}


def test_two_visitors_do_not_see_each_other(sample):
    other = {**sample, "items": sample["items"][:1]}
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(plan, [sample, other] * 4))
    assert [len(p["items"]) for p in got] == [len(sample["items"]), 1] * 4
    assert len({p["cost"] for p in got[::2]}) == 1


def test_an_answer_for_something_no_longer_offered_is_set_aside(sample):
    sample["items"][2]["launch_fixed"] = True
    p = plan(sample, [{"item": "R3", "give": "move_launch", "answer": "agreed"}])
    assert p["stale_answers"][0]["item"] == "R3"


def test_wrong_input_gets_a_sentence_not_a_crash(sample):
    def refused(change):
        body = client.get("/api/sample").json()
        change(body)
        r = client.post("/api/plan", json={"setup": body})
        assert r.status_code == 422
        return r.json()["detail"]

    assert "Monday" in refused(lambda s: s.update(start="2027-01-12"))
    assert "needs its own" in refused(lambda s: s["items"].append(s["items"][0]))
    assert "launch date" in refused(lambda s: s["items"][0].update(launch=None))
    assert "days" in refused(lambda s: s["items"][0].update(days=0.3))
    assert refused(lambda s: s.update(start="0001-01-01"))
    assert refused(lambda s: s.update(start="9999-12-27"))
    assert client.post("/api/plan", content=b"{", headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/import", json={"text": "x" * 300_000}).status_code == 413


def test_empty_work_and_a_team_that_is_away(sample):
    assert plan({**sample, "items": []})["fits"]
    for person in sample["people"]:
        person["days_per_week"] = 0
    p = plan(sample)
    assert p["breaches"] and p["load"][0]["available"] == 0


def test_pasted_table_keeps_good_rows_and_explains_bad_ones(sample):
    text = (
        "kind,title,owner,needs,days,arrived,data,severity,exposure,exploited,eng_days\n"
        "finding,Open admin port,Platform lead,infra,1,2027-01-05,none,high,internet,yes,1\n"
        "finding,No severity,Platform lead,infra,1,2027-01-05,none,,internet,no,1\n"
        "finding,Odd flag,Platform lead,infra,1,2027-01-05,none,low,internet,maybe,1\n"
        "review,No launch,Booking lead,appsec payments,2,2027-01-05,card,,,,\n"
    )
    got = client.post("/api/import", json={"text": text}).json()
    assert [i["title"] for i in got["items"]] == ["Open admin port"]
    assert [r["row"] for r in got["rejected"]] == [3, 4, 5]
    assert "severity" in got["rejected"][0]["why"] and "yes or no" in got["rejected"][1]["why"]
    tabbed = client.post("/api/import", json={"text": text.replace(",", "\t")}).json()
    assert len(tabbed["items"]) == 1
    sample["items"].append({**got["items"][0], "id": "X1"})
    assert next(i for i in plan(sample)["items"] if i["item"] == "X1")["level"] == 2
    for broken in ("", "a,b\n1,2", "kind,title\nreview,x"):
        assert client.post("/api/import", json={"text": broken}).status_code == 422


def test_one_more_engineer_of_the_right_kind_helps_and_the_wrong_kind_does_not(sample):
    options = client.post("/api/hire", json={"setup": sample}).json()["options"]
    cost = {o["like"]: o["cost"] for o in options}
    assert cost["AppSec engineer"] == 0
    assert cost["Cloud security engineer"] == 21  # vendor 5 x 3, light review 4, answer after the promise 2


def test_the_record_lists_what_was_agreed_and_refused(sample):
    r = plan(sample, [no("R3", "vendor"), {"item": "R3", "give": "move_launch", "answer": "agreed"}])["record"]
    agreed, refused = r.index("## Agreed"), r.index("## Refused")
    assert "AI assistant" in r[agreed:r.index("## Still")] and "using vendor days" in r[refused:r.index("## Escalated")]


def test_a_no_that_makes_a_miss_worse_is_not_called_free(sample):
    p = plan(sample, [no("R3", "vendor"), no("R3", "move_launch"), no("F2", "extend_fix")])
    by_item = {g["item"]: g for g in p["gives"]}
    # The assistant is a week late already. Without the moved card storage launch it slips further.
    card = by_item["R1"]
    assert card["if_no_price"] == "as many missed dates, but worse ones"
    assert any("AI assistant" in s and "even later" in s for s in card["if_no_steps"])
    # Here the miss passes from the assistant to audit work, which weighs more.
    export = by_item["R4"]
    assert export["if_no_price"] == "as many missed dates, but worse ones"
    assert any("Penetration test" in s and "misses its date" in s for s in export["if_no_steps"])
    assert any("AI assistant" in s and "makes its date" in s for s in export["if_no_steps"])


def test_wrong_input_is_named_by_its_title_and_in_plain_words(sample):
    def said(change):
        body = client.get("/api/sample").json()
        change(body)
        return client.post("/api/plan", json={"setup": body}).json()["detail"]

    assert said(lambda s: s["items"][0].update(arrived="2028-01-01")).startswith("“Card storage moves")
    assert "“Card storage moves to a new payment provider” days" in said(lambda s: s["items"][0].update(days=0.3))
    assert said(lambda s: s.update(holidays=["soon"])) == "holidays: write a date like 2027-01-18"
    many = [{**sample["items"][0], "id": f"N{n}"} for n in range(41)]
    assert said(lambda s: s.update(items=many)) == "items: at most 40, this has 41"


def test_a_hire_that_swaps_one_request_for_another_shows_both(sample):
    sample["people"][2]["skills"].append("appsec")
    options = client.post("/api/hire", json={"setup": sample}).json()["options"]
    infra = next(o for o in options if o["like"] == "Infrastructure security engineer")
    assert infra["cost"] > 0 and infra["no_longer_needed"] and infra["needed_instead"]
