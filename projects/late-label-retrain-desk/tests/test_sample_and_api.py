import asyncio
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from latelabel import files, main, sample
from latelabel.main import app
from latelabel.selfcheck import verdicts

client = TestClient(app, raise_server_exceptions=False)
HEAD = "case_date,score,outcome_date,segment,x_price\n"


def ask(path, **body):
    return client.post(f"/api/{path}", json=body)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_monday_table_shows_where_the_plain_ratio_and_the_desk_disagree():
    rows = {m["id"]: m for m in client.get("/api/models").json()["models"]}
    assert {k: (m["plain"]["alarm"], m["verdict"]["action"]) for k, m in rows.items()} == {
        "disputes": (True, "retrain"), "callbacks": (False, "recalibrate"),
        "fraud": (True, "wait"), "claims": (True, "hold")}


def test_guided_path_disputes():
    r = ask("review", model="disputes").json()
    assert r["verdict"]["segments"] == ["Pay later"]
    c = ask("compare", model="disputes").json()
    assert c["pick"] == "corrected"
    assert min(c["rows"], key=lambda x: x["loss_plain"])["id"] == "newest"
    o = ask("replay", model="disputes", check_cost=6, miss_cost=90).json()
    cost = {x["id"]: x["cost"] for x in o["rows"]}
    assert min(cost, key=cost.get) == "corrected" and max(cost, key=cost.get) == "newest"


def test_guided_path_fraud_waits_and_then_settles():
    r = ask("review", model="fraud").json()
    until = r["verdict"]["until"]
    assert until == "2026-06-26"
    assert ask("compare", model="fraud").json()["pick"] is None
    later = ask("review", model="fraud", as_of=until, window_end=r["window_end"]).json()
    assert later["verdict"]["action"] == "hold" and later["finished_only"]


def test_the_sample_file_gives_the_same_answer_when_it_comes_back():
    f = client.get("/api/sample-file/disputes")
    assert f.headers["cache-control"] == "private, no-store"
    mine = ask("review", csv=f.text, window=90).json()
    ours = ask("review", model="disputes").json()
    assert mine["as_of"] == ours["as_of"]
    assert mine["verdict"]["action"] == "retrain" and mine["overall"] == pytest.approx(ours["overall"])
    assert ask("replay", csv=f.text, window=90).status_code == 422  # the future is not in the file


def test_replay_of_an_uploaded_file_from_an_earlier_date():
    text = client.get("/api/sample-file/callbacks").text
    o = ask("replay", csv=text, window=30, as_of="2026-02-23", check_cost=25, miss_cost=180)
    assert o.status_code == 200 and o.json()["cases"] > 1000


@pytest.mark.parametrize(("text", "says"), [
    ("", "first line"),
    ("a,b\n1,2\n", "Missing: case_date"),
    ("a" * 200_000, "not readable as CSV"),
    (HEAD, "no cases"),
    (HEAD + "27/04/2026,0.1,,A,1\n", "Line 2: case_date"),
    (HEAD + "2026-04-01,12%,,A,1\n", "Line 2: score"),
    (HEAD + "2026-04-01,nan,,A,1\n", "Line 2: score"),
    (HEAD + "2026-04-01,0.1,2026-03-01,A,1\n", "before the case"),
    (HEAD + "2026-04-01,0.1,,A\n", "4 values"),
    (HEAD + "2026-04-01,0.1,,A,cheap\n", "must hold numbers"),
    (HEAD + "2026-04-01,0.1,,A,inf\n", "finite"),
    (HEAD + "2026-04-01,0.1,,A,1\n", "older cases"),
])
def test_a_bad_file_gets_a_reason(text, says):
    r = ask("review", csv=text)
    assert r.status_code == 422 and says in r.json()["detail"]


def test_late_outcomes_and_gaps_are_reported():
    log, notes = files.parse(HEAD + "2026-01-01,0.1,2026-04-30,A,1\n2026-01-01,0.1,,,\n", 90)
    assert log.delay.tolist() == [-1, -1] and log.names == ["(blank)", "A"]
    assert "more than 90 days" in notes[0] and "filled" in notes[1]


@pytest.mark.parametrize(("body", "says"), [
    ({"model": "nope"}, "Choose one"), ({"model": "claims", "weeks": 0}, "Weeks under review"),
    ({"model": "claims", "as_of": "2020-01-01"}, "older cases"),
    ({"model": "claims", "as_of": "2030-01-01"}, "No scored cases"),
])
def test_bad_settings_get_a_reason(body, says):
    r = ask("review", **body)
    assert r.status_code == 422 and says in r.json()["detail"]


def test_costs_that_make_no_sense_are_refused():
    assert "never pays" in ask("replay", model="claims", check_cost=50, miss_cost=50).json()["detail"]


def test_too_large_a_file_is_refused():
    assert ask("review", csv="x" * 6_100_000).status_code == 413
    # Without a length in the request the size is counted while it arrives.
    chunks = (b"x" * 1_000_000 for _ in range(7))
    assert client.post("/api/review", content=chunks).status_code == 413


def test_large_files_are_worked_on_one_at_a_time_and_a_crowd_is_told_to_come_back(monkeypatch):
    now, most = [], []

    def slow(*_):
        now.append(1)
        most.append(len(now))
        time.sleep(0.02)
        now.pop()
        raise ValueError("read")

    monkeypatch.setattr(files, "parse", slow)

    async def crowd(n):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://desk") as c:
            body = {"csv": "x" * (main.LARGE + 1)}
            return [r.status_code for r in await asyncio.gather(*(c.post("/api/review", json=body) for _ in range(n)))]

    codes = asyncio.run(crowd(main.MAX_WAITING + 3))
    assert max(most) == 1
    assert codes.count(422) == main.MAX_WAITING and codes.count(503) == 3


def test_healthy_periods_rarely_get_an_order_to_change_the_model():
    count = verdicts(sample.BY_ID["disputes"], 20, healthy=True)
    assert count["plain alarm"] == 20
    assert count["retrain"] + count["recalibrate"] <= 2
