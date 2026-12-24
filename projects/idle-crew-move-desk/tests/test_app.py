from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from movedesk.main import app

client = TestClient(app)


@pytest.fixture
def sample():
    return client.get("/api/sample").json()


def check(tables, **settings):
    r = client.post("/api/check", json={"tables": tables, "settings": settings})
    assert r.status_code == 200, r.text
    return r.json()


def apply(s, move, live=None, **more):
    body = {"tables": s["tables"], "move": move["id"], "live": live or s["tables"]["calendar"], **more}
    return client.post("/api/apply", json=body)


def test_the_numbers_of_the_first_screen(sample):
    b = check(sample["tables"])
    assert b["standing"] == ["Crew 07", "Crew 10", "Crew 12", "Crew 14", "Crew 20"] and b["standingCost"] == 5 * 7500
    assert b["unknown"] == ["Crew 05"] and "Crew 05" not in b["standing"]
    assert [(m["crew"], m["job"], m["value"]) for m in b["moves"]] == [
        ("Crew 20", "J-343", 33863), ("Crew 12", "J-306", 31653), ("Crew 03", "J-310", 30000), ("Crew 07", "J-302", 22500)]
    assert (b["value"], b["truckWorth"]) == (118016, 7500)
    codes = {c["name"]: c["code"] for c in b["crews"]}
    assert codes["Crew 18"] == codes["Crew 19"] == "swapped" and codes["Crew 16"] == "past" and codes["Crew 09"] == "late"


def test_a_third_truck_moves_crew_07_today(sample):
    b = check(sample["tables"], trucks=3)
    assert b["value"] == 125516 and next(m for m in b["moves"] if m["crew"] == "Crew 07")["today"]


def test_dear_haul_miles_change_the_advice(sample):
    b = check(sample["tables"], mile_cost=150)
    assert "J-306" not in [m["job"] for m in b["moves"]]  # 316 extra miles x 150 is more than the move saves


def test_all_moves_can_be_made_one_after_the_other(sample):
    channel = []
    for _ in range(4):
        move = check(sample["tables"])["moves"][0]
        r = apply(sample, move, channel=channel).json()
        sample["tables"]["calendar"], channel = r["calendar"], r["channel"]
    b = check(sample["tables"])
    assert b["moves"] == [] and len(channel) == 5 and b["standing"] == ["Crew 10", "Crew 14"]


def test_conflict_writes_nothing_and_the_new_plan_goes_through(sample):
    move = check(sample["tables"])["moves"][1]
    edit = client.post("/api/edit", json={"live": sample["tables"]["calendar"], "event": "E-517"}).json()
    r = apply(sample, move, live=edit["calendar"])
    assert r.status_code == 409 and [c["event"] for c in r.json()["changed"]] == ["E-517"] and "calendar" not in r.json()
    sample["tables"]["calendar"] = edit["calendar"]
    again = next(m for m in check(sample["tables"])["moves"] if m["crew"] == "Crew 12")
    assert again["lateSaved"] == 2 and move["lateSaved"] == 4
    assert apply(sample, again).status_code == 200


def test_lost_answer_then_send_again(sample):
    move = check(sample["tables"])["moves"][0]
    r = apply(sample, move, fault=True).json()
    assert [s["result"] for s in r["sent"]] == ["no-answer"] and len(r["channel"]) == 1
    r = client.post("/api/post", json={"note": r["sent"][0]["note"], "channel": r["channel"]}).json()
    assert r["result"] == "already" and len(r["channel"]) == 1


def test_taking_a_job_tells_both_crews(sample):
    move = check(sample["tables"])["moves"][1]
    r = apply(sample, move, fault=True).json()
    assert [(s["note"]["to"], s["result"]) for s in r["sent"]] == [("Crew 12", "no-answer"), ("Crew 09", "posted")]
    assert [n["to"] for n in r["channel"]] == ["Crew 12", "Crew 09"]


def test_swapping_the_records_clears_both_crews(sample):
    r = client.post("/api/swap", json={"machines": sample["tables"]["machines"], "crews": ["Crew 18", "Crew 19"]}).json()
    sample["tables"]["machines"] = r["machines"]
    codes = {c["name"]: c["code"] for c in check(sample["tables"])["crews"]}
    assert codes["Crew 18"] == codes["Crew 19"] == "ok"


@pytest.mark.parametrize("change, status, says", [
    ({"tables": {}}, 422, "missing"),
    ({"settings": {"trucks": -1}}, 422, "trucks"),
    ({"settings": {"today": "2026-03-14"}}, 422, "weekend"),
    ({"settings": {"idle_cost": "a lot"}}, 422, "idle_cost"),
])
def test_wrong_input_gets_a_plain_message(sample, change, status, says):
    r = client.post("/api/check", json={"tables": sample["tables"]} | change)
    assert r.status_code == status and says in r.json()["message"]


def test_too_much_input_is_refused(sample):
    r = client.post("/api/check", json={"tables": sample["tables"] | {"jobs": "x" * 1_000_000}})
    assert r.status_code == 413


def test_days_far_away_are_no_crash(sample):
    for today, status in (("0001-01-01", 422), ("9999-12-31", 422), ("2100-12-31", 200), ("2000-01-03", 200)):
        r = client.post("/api/check", json={"tables": sample["tables"], "settings": {"today": today}})
        assert r.status_code == status


def test_a_year_off_and_a_typing_error_in_the_tons(sample):
    sample["tables"]["time_off"] += "Crew 10,Crusher operator,2026-03-01,2029-03-01\n"
    sample["tables"]["jobs"] = sample["tables"]["jobs"].replace(",5600,", ",5000000,")
    assert "Thu Mar 1" in str(check(sample["tables"])["crews"])


def test_visitors_do_not_share_anything(sample):
    move = check(sample["tables"])["moves"][0]
    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(lambda _: apply(sample, move).json(), range(8)))
    assert all(a == answers[0] and a["written"] == 3 for a in answers)


def test_card_is_an_adaptive_card(sample):
    b = check(sample["tables"])
    assert b["briefing"]["type"] == "AdaptiveCard"
    assert "5 crews standing, $37,500 a day" in b["briefing"]["body"][1]["text"]
    assert client.get("/health").json() == {"ok": True}
