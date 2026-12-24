import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import sleep

import pytest
from fastapi.testclient import TestClient

from exitdesk import main
from exitdesk.csvio import ENV_HEADER, environments_csv, finished_csv
from exitdesk.decision import money
from exitdesk.main import app
from exitdesk.model import Plan
from exitdesk.sample import SAMPLE

client = TestClient(app)


def test_health_and_sample():
    assert client.get("/health").status_code == 200
    assert client.get("/api/sample").json()["environments"]


def test_wrong_input_is_a_422_with_a_sentence():
    raw = client.get("/api/sample").json()
    raw["environments"][0]["weeks"] = -3
    r = client.post("/api/decide", json=raw)
    assert r.status_code == 422
    assert raw["environments"][0]["name"] in r.json()["errors"][0]
    assert client.post("/api/decide", content="{nope", headers={"content-type": "application/json"}).status_code == 422
    nan = client.post("/api/decide", content='{"as_of": NaN}', headers={"content-type": "application/json"})
    assert nan.status_code == 422


def test_huge_body_is_refused():
    assert client.post("/api/decide", content="x" * 300_000).status_code == 413


def test_two_visitors_at_once_do_not_see_each_others_plan():
    one = client.get("/api/sample").json()
    two = client.get("/api/sample").json()
    two["hosting"]["monthly_fee"] = 1
    alone = [client.post("/api/decide", json=p).json()["options"] for p in (one, two)]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda p: client.post("/api/decide", json=p).json()["options"], [one, two] * 4))
    assert got == alone * 4


def test_csv_round_trip():
    p = Plan.model_validate(SAMPLE)
    r = client.post("/api/import", json={"plan": SAMPLE, "environments_csv": environments_csv(p),
                                         "finished_csv": finished_csv(p)})
    assert r.status_code == 200
    assert Plan.model_validate(r.json()) == p


@pytest.mark.parametrize("row, words", [
    ("Client X,ten,no,1,1,1,no,,2,1000,,0", ["line 2", "weeks", "ten"]),
    ("Client X,10,maybe,1,1,1,no,,2,1000,,0", ["line 2", "started", "maybe"]),
    ("Client X,10,no,1,1,1,no,,2,1000,2027-13-01/2027-14-01,0", ["line 2", "freezes"]),
    ("Client X,10,no", ["line 2", "columns"]),
])
def test_csv_errors_name_the_line_and_the_column(row, words):
    r = client.post("/api/import", json={"plan": SAMPLE, "environments_csv": f"{ENV_HEADER}\n{row}\n",
                                         "finished_csv": None})
    assert r.status_code == 422
    for w in words:
        assert w in r.json()["errors"][0]


def test_note_carries_the_figures_on_the_screen():
    r = client.post("/api/decide", json=client.get("/api/sample").json()).json()
    chosen = next(o for o in r["options"] if o["key"] == r["choice"])
    assert f"Expected cost {money(chosen['expected'])}." in r["note"]


def test_health_answers_while_plans_wait_in_line(monkeypatch):
    release = Event()
    monkeypatch.setattr(main, "decide", lambda plan: release.wait(10) and {})
    changed = {**SAMPLE, "dark_tolerance_pct": 6}
    with TestClient(app) as one, ThreadPoolExecutor(61) as pool:
        waiting = [pool.submit(one.post, "/api/decide", json=changed) for _ in range(60)]
        sleep(1)
        try:
            assert pool.submit(one.get, "/health").result(timeout=3).status_code == 200
        finally:
            release.set()
        assert {w.result().status_code for w in waiting} == {200}


def test_a_broken_character_is_refused_not_a_crash():
    body = json.dumps(SAMPLE).replace("Skylark Air", "\\ud800", 1)
    r = client.post("/api/decide", content=body, headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json()["errors"]


@pytest.mark.parametrize("text", ["", "name,planned,actual\n" + '"' + "x" * 140_000 + '",1,2', "name,planned,actual\n\n"])
def test_a_list_that_cannot_be_read_is_a_422(text):
    r = client.post("/api/import", json={"plan": SAMPLE, "finished_csv": text})
    assert r.status_code == 422 and r.json()["errors"]


def test_loading_the_lists_keeps_the_freeze_a_client_agreed_to_lift():
    p = Plan.model_validate(SAMPLE)
    p.environments[3].freeze_lifted = True
    r = client.post("/api/import", json={"plan": p.model_dump(mode="json"), "environments_csv": environments_csv(p)})
    assert Plan.model_validate(r.json()) == p


def test_numbers_as_a_sheet_writes_them():
    row = 'Client X,10,no,1,1,1,no,,2,"$1,250,000",,0'
    r = client.post("/api/import", json={"plan": SAMPLE, "environments_csv": f"{ENV_HEADER}\n{row}\n"})
    assert r.json()["environments"][0]["aws_monthly"] == 1_250_000
    r = client.post("/api/import", json={"plan": SAMPLE, "environments_csv": f"{ENV_HEADER}\n{row.replace('1,250,000', '1,25')}\n"})
    assert r.status_code == 422, "a decimal comma must not turn into another number"


def test_errors_use_the_names_on_the_screen():
    raw = {**SAMPLE, "hosting": {**SAMPLE["hosting"], "renewal_months": 0}}
    assert client.post("/api/decide", json=raw).json()["errors"] == [
        "Renews by itself for, months: must be greater than or equal to 1"]
