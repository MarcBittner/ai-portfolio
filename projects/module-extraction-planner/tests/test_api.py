from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from extraction.main import app

client = TestClient(app)


@pytest.fixture(scope="module")
def sample():
    return client.get("/api/sample").json()


def analyse(sample, **choices):
    r = client.post("/api/analyse", json={**sample, "choices": choices})
    assert r.status_code == 200, r.text
    body = r.json()
    return body, {m["name"]: m for m in body["modules"]}


def test_the_story_the_sample_tells(sample):
    body, m = analyse(sample)
    assert body["next"] == "documents"
    assert m["billing"]["verdict"] == "no_room" and "Flood endorsement" in m["billing"]["reason"]

    body, m = analyse(sample, designs={"payments#create": "retry"})
    assert m["billing"]["fit"]["fits"] and m["billing"]["fit"]["slips"] == {}
    assert m["billing"]["verdict"] == "unsafe" and "policies twice" in m["billing"]["reason"]
    assert body["next"] == "documents"

    body, m = analyse(sample, fixed={"Flood endorsement": False})
    assert body["next"] == "billing" and m["billing"]["fit"]["slips"]["Flood endorsement"] == 1


def test_naming_the_owner_of_a_table_opens_modules(sample):
    body, m = analyse(sample)
    assert body["unowned"] == ["customers"] and m["underwriting"]["verdict"] == "gap"
    body, m = analyse(sample, owners={"customers": "policies"})
    assert body["unowned"] == [] and m["underwriting"]["verdict"] == "can"


def test_every_shared_transaction_carries_its_drill(sample):
    body, m = analyse(sample)
    shared = [w for w in m["billing"]["boundary"]["work"] if w["kind"] == "shared"]
    assert len(shared) == 4
    for w in shared:
        assert set(body["drills"][w["shape"]]) == {"call", "retry", "outbox", "reserve"}


def test_two_visitors_do_not_see_each_other(sample):
    def visit(n):
        fixed = {"Flood endorsement": bool(n % 2)}
        return analyse(sample, fixed=fixed)[0]["next"]

    with ThreadPoolExecutor(6) as pool:
        assert list(pool.map(visit, range(12))) == ["billing", "documents"] * 6


def test_no_value_from_the_log_comes_back(sample):
    log = "2026-03-02 09:00:00 UTC [1] LOG:  statement: UPDATE policies SET holder = 'Secret Holder' /*job:J,pack:policies*/"
    r = client.post("/api/analyse", json={"log": log, "plan": sample["plan"], "choices": {}})
    assert r.status_code == 200 and "Secret Holder" not in r.text


@pytest.mark.parametrize("change,where,words", [
    ({"log": "not a log"}, "log", "PostgreSQL"),
    ({"plan": "team: [unclosed"}, "plan", "Line"),
    ({"plan": "a: &x [1]\nb: *x"}, "plan", "aliases"),
    ({"plan": "just text"}, "plan", "YAML"),
    ({"plan": "starts_on: 2026-03-02\nteam: {engineers: -1, focus: 1}\nmodules: {}"}, "plan", "team.engineers"),
    ({"plan": "[" * 5000}, "plan", ""),
    ({"choices": {"owners": {"customers": "nobody"}}}, "choices", "nobody"),
    ({"choices": {"engineers": 99}}, "choices", "engineers"),
    ({"plan": "x" * 100_001}, "plan", "100,000"),
    ({"log": None}, "log", "string"),
])
def test_bad_input_says_where_and_what(sample, change, where, words):
    r = client.post("/api/analyse", json={**sample, "choices": {}, **change})
    assert r.status_code == 422
    assert r.json()["where"] == where and words in r.json()["message"]


def test_a_table_with_two_owners_is_refused(sample):
    plan = sample["plan"].replace("tables: [quotes, ", "tables: [invoices, ")
    r = client.post("/api/analyse", json={**sample, "plan": plan, "choices": {}})
    assert r.status_code == 422 and "Give it one owner" in r.json()["message"]


def test_too_large_is_refused_before_it_is_read():
    r = client.post("/api/analyse", content=b"x" * 2_100_000, headers={"content-type": "application/json"})
    assert r.status_code == 413
    r = client.post("/api/analyse", content=iter([b"{}"]), headers={"content-type": "application/json"})
    assert r.status_code == 411


def test_health():
    assert client.get("/health").status_code == 200
