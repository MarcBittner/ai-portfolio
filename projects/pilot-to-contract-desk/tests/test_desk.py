"""The sample proposal, step by step, through the real addresses."""
import random
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pilotdesk.main import MAX_BODY, create_app

HAND, PHOTO = "Handwritten scan", "Photos with a short note"


@pytest.fixture
def client(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    (tmp_path / "404.html").write_text("<h1>There is no page at this address</h1>")
    (tmp_path / "assets" / "a.js").write_text("1")
    return TestClient(create_app(tmp_path))


@pytest.fixture
def body(client):
    s = client.get("/api/sample").json()
    return {"tables": s["tables"], **{k: s[k] for k in ("bar", "person_hour", "credit", "draft_design")}, "forced": [], "plan": None}


def ask(client, body, **change):
    r = client.post("/api/desk", json={**body, **change})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_draft_rests_on_the_wrong_mix(client, body):
    d = ask(client, body)["draft"]
    # 147 + 77 + 8 + 43 right of 300.
    assert (d["pilot_right"], d["cases"]) == (275, 300)
    # 0.98 x 3000 + 77/84 x 4200 + 0.5 x 2600 + 0.86 x 2200 = 9982 of 12000.
    assert d["mix_right"] == pytest.approx(9982 / 12000)
    assert d["sign"]["right"] == 78 and d["miss"] > 0.99 and d["saving"] < 0


def test_the_plan_by_kind_can_be_signed(client, body):
    p = ask(client, body)["plan"]
    assert p["holds"] and p["sign"] == {"right": 93, "alone": 63}
    assert [k["name"] for k in p["kinds"] if k["design"] is None] == [HAND]
    assert p["saving"] > 55_000 and p["miss"] < 0.05


def test_a_lower_bar_lets_the_scans_in_and_then_fails_on_the_other_half(client, body):
    p = ask(client, body, bar=0.9)["plan"]
    assert next(k for k in p["kinds"] if k["name"] == HAND)["design"]
    assert not p["holds"] and p["sign"]["right"] == 84


def test_a_higher_bar_sends_more_to_people(client, body):
    p = ask(client, body, bar=0.95)["plan"]
    assert {k["name"] for k in p["kinds"] if k["design"] is None} == {HAND, PHOTO}
    assert p["sign"]["alone"] < 63


def test_scans_that_must_be_automated_have_no_plan_and_the_page_says_what_would_do(client, body):
    a = ask(client, body, forced=[HAND])
    assert a["plan"] is None
    assert a["highest"] is not None and a["highest"] < 0.92
    hand = next(k for k in a["kinds"] if k["name"] == HAND)
    assert (hand["cases"], hand["measured"], hand["to_prove"]) == (16, 8, 27)      # 0.1 ** (1 / 28) = 0.921


def test_a_plan_made_by_hand_is_measured_as_it_is(client, body):
    p = ask(client, body, plan={k: {"design": "Tool-using agent", "threshold": 0} for k in
                                [x["name"] for x in ask(client, body)["kinds"]]})["plan"]
    assert p["by_hand"] and p["sign"]["alone"] == 100 and not p["holds"]


def test_more_cases_raise_the_floor_and_say_where(client, body):
    more = ask(client, body)["more"]
    assert more[0]["floor"] >= more[-1]["floor"]
    assert all(m["name"] != HAND for m in more)
    assert more[0]["name"] == PHOTO


def test_a_plan_that_reaches_the_bar_and_does_not_pay_is_not_called_out_of_reach(client, body):
    a = ask(client, body, person_hour=0)      # nothing to save, so each run and each mistake is a loss
    assert a["plan"] is None and a["unpaid"]
    assert a["highest"] >= 0.92
    assert not ask(client, body, forced=[HAND])["unpaid"]


def test_one_design_for_all_that_loses_money_is_shown_with_its_loss(client, body):
    one = ask(client, body, bar=0.7, person_hour=1)["single"]
    assert one["sign"] and one["saving"] < 0


def test_a_setting_out_of_range_is_named_as_on_the_page(client, body):
    for change, said in (({"bar": 1.5}, "Promised right must be from 50 to 99%."), ({"person_hour": None}, "Cost of a person's hour must be"),
                         ({"credit": -1}, "Credit for a missed month must be")):
        r = client.post("/api/desk", json={**body, **change})
        assert r.status_code == 422 and r.json()["detail"].startswith(said)


def test_wrong_input_is_refused_in_words(client, body):
    for change in ({"bar": 2}, {"bar": 0}, {"person_hour": -1}, {"credit": "x"}, {"tables": {}}, {"forced": ["x"] * 99}, {"draft_design": ""},
                   {"plan": {HAND: {"design": "Tool-using agent", "threshold": 7}}}):
        r = client.post("/api/desk", json={**body, **change})
        assert r.status_code == 422 and isinstance(r.json()["detail"], str), change
    r = client.post("/api/desk", json={**body, "tables": {**body["tables"], "kinds": "kind\n"}})
    assert r.status_code == 422 and r.json()["faults"][0]["table"] == "kinds"
    assert client.post("/api/desk", json={**body, "draft_design": "Magic"}).status_code == 422
    assert client.post("/api/desk", json={**body, "plan": {HAND: {"design": "Magic", "threshold": 0}}}).status_code == 422
    assert client.post("/api/desk", content=b"x" * (MAX_BODY + 1)).status_code == 413
    assert client.post("/api/desk", content=b"{").status_code == 422


def test_clause_and_its_check(client):
    f = {"client": "Freight insurer", "right": 93, "alone": 63, "by_system": ["Typed claim form"], "by_people": [HAND]}
    c = client.post("/api/clause", json=f).json()
    assert c["by"] == "rules" and all(x["ok"] for x in c["checks"])
    r = client.post("/api/check", json={"facts": f, "text": c["text"] + " We guarantee it."}).json()
    assert [x["rule"] for x in r["checks"] if not x["ok"]] == ["words"]


def test_the_largest_input_gets_an_answer(client, body):
    rnd = random.Random(1)
    kinds = "kind,cases_per_month,minutes_by_hand,cost_of_a_mistake\n" + "".join(f"K{i},{100 + i * 37},{5 + i},{20 + 13 * i}\n" for i in range(8))
    log = "case,kind,design,confidence,right,run_cost\n" + "".join(
        f"C{n},K{i},D{d},{(c := rnd.random()):.2f},{'yes' if rnd.random() < 0.8 + 0.18 * c else 'no'},{0.05 * (d + 1):.2f}\n"
        for i in range(8) for n in range(150) for d in range(5))
    a = ask(client, body, tables={"kinds": kinds, "log": log}, draft_design="D0")
    assert a["plan"]


def test_two_visitors_do_not_mix(client, body):
    got = {}
    each = [threading.Thread(target=lambda b=b: got.update({b: ask(client, body, bar=b)["plan"]["sign"]["alone"]})) for b in (0.92, 0.95)]
    for t in each:
        t.start()
    for t in each:
        t.join()
    assert got[0.92] == 63 and got[0.95] < 63


def test_pages_and_headers(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]
    assert client.get("/api/sample").headers["cache-control"] == "private, no-store"
    assert "no page" in client.get("/nowhere").text
