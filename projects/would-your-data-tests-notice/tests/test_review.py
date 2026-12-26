import concurrent.futures as cf

import pytest
from fastapi.testclient import TestClient

from noticing import testfile
from noticing.checks import Wrong
from noticing.main import app
from noticing.programs import PROGRAMS, rent
from noticing.review import add_planned, built, files, review


@pytest.fixture(scope="module")
def first():
    return review({}, 1, 2)


def fault(r, program, key):
    p = next(x for x in r["programs"] if x["id"] == program)
    return next(f for f in p["faults"] if f["id"] == key)


def test_the_sample_is_green_and_lets_most_mistakes_through(first):
    assert (first["tests"], first["green"], first["planted"]) == (43, 43, 32)
    assert first["reach"] == 22
    assert [(p["tests"], p["reach"]) for p in first["programs"]] == [(22, 10), (13, 6), (8, 6)]


def test_a_file_loaded_twice_adds_that_countys_money_once_more(first):
    _, rows = rent(PROGRAMS[0].rows.__globals__["TODAY"])["raw_payments"]
    trained = {r[0] for r in rent(PROGRAMS[0].rows.__globals__["TODAY"])["raw_applications"][1] if r[5]}
    everything = sum(r[3] for r in rows if r[1] not in trained)
    barlow = sum(r[3] for r in rows if r[2] == "002" and r[1] not in trained)
    f = fault(first, "rent", "twice")
    assert f["state"] == "missed"
    assert (f["effect"]["totals"][1]["right"], f["effect"]["totals"][1]["wrong"]) == (everything, everything + barlow)
    assert [c["county"] for c in f["effect"]["counties"]] == ["Barlow"]


def test_a_mistake_that_leaves_the_report_alone_is_not_counted(first):
    assert fault(first, "visits", "hours")["state"] == "harmless"
    assert fault(first, "rent", "filter")["state"] == "harmless"


def test_a_test_that_only_warns_does_not_stop_the_report(first):
    assert fault(first, "meals", "spelling")["state"] == "warned"
    strict = files()["meals"].replace("severity: warn", "severity: error")
    assert fault(review({"meals": strict}, 1, 2), "meals", "spelling")["state"] == "caught"


def test_the_tolerance_decides_what_counts(first):
    assert fault(first, "rent", "old")["effect"]["off"] == 1.4
    assert fault(review({}, 1.4, 2), "rent", "old")["state"] == "harmless"


def test_offered_tests_are_green_on_the_good_loads_and_do_what_they_promise(first):
    for hours in (1, 2, 4):
        before = review({}, 1, hours)
        after = review(add_planned({}, 1, hours, None), 1, hours)
        assert after["green"] == after["tests"]
        assert not any(p["noisy"] for p in after["programs"])
        assert after["yearly"] == before["after"]
        assert before["minutes"] <= hours * 60


def test_more_time_never_notices_less():
    left = [review({}, 1, h)["after"] for h in (0, 0.5, 1, 2, 3, 6)]
    assert left == sorted(left, reverse=True)
    assert left[0] == review({}, 1, 0)["yearly"]


def test_a_test_that_is_red_today_notices_nothing():
    text = testfile.add(files()["rent"], testfile.read("models: [{name: fct_payments, columns: [{name: amount, tests: [{dbt_utils.accepted_range: {max_value: 500}}]}]}]")[0])
    r = review({"rent": text}, 1, 2)
    p = r["programs"][0]
    assert p["red"] == ["accepted_range on fct_payments.amount: any to 500"]
    assert p["reach"] == 10


def test_a_test_that_failed_on_an_earlier_good_load_is_named_noisy():
    w = built("rent")[0]
    grew = w.con.execute("select count(*) from load_4.raw_payments").fetchone()[0] - w.con.execute("select count(*) from load_3.raw_payments").fetchone()[0]
    now = w.con.execute("select count(*) from load_5.raw_payments").fetchone()[0] - w.con.execute("select count(*) from load_4.raw_payments").fetchone()[0]
    assert grew != now
    n3, n4 = (w.con.execute(f"select count(*) from load_{i}.raw_payments").fetchone()[0] for i in (3, 4))
    limits = sorted([grew * 100 / n3, now * 100 / n4])
    text = "sources: [{name: s, tables: [{name: raw_payments, tests: [{row_count_change: {max_percent: %f}}]}]}]" % (sum(limits) / 2)
    p = review({"rent": text}, 1, 2)["programs"][0]
    assert len(p["noisy"]) + len(p["red"]) == 1


def test_an_unknown_column_is_named_with_its_program():
    with pytest.raises(Wrong, match="Rent assistance: The table fct_payments has no column nope"):
        review({"rent": "models: [{name: fct_payments, columns: [{name: nope, tests: [unique]}]}]"}, 1, 2)


def test_an_empty_file_lets_every_harmful_mistake_through():
    p = review({"visits": ""}, 1, 0)["programs"][2]
    assert (p["tests"], p["reach"]) == (0, 9)


def test_the_server_keeps_visitors_apart_and_refuses_in_words():
    with TestClient(app) as c:
        assert c.get("/health").json() == {"status": "ok"}
        a, b = {"files": {}}, {"files": {"visits": ""}}
        with cf.ThreadPoolExecutor(4) as pool:
            got = [r.json() for r in pool.map(lambda x: c.post("/api/review", json=x), [a, b, a, b])]
        assert got[0] == got[2] and got[1] == got[3] and got[0]["reach"] == 22 and got[1]["reach"] == 25
        assert "no-store" in c.get("/api/programs").headers["cache-control"]
        for path, body in [("/api/review", {"files": {"x": ""}}), ("/api/review", {"hours": 999}), ("/api/review", {"files": {"rent": "a: ["}}), ("/api/table", {"csv": ""}),
                           ("/api/review", {"files": 3}), ("/api/add", {"tolerance": -1})]:
            r = c.post(path, json=body)
            assert r.status_code == 422 and len(r.json()["problem"]) > 10
        assert c.post("/api/review", content=b"x" * 800_000).status_code == 413
        assert c.post("/api/review", content=b"{").status_code == 422
        assert c.get("/../../etc/passwd").status_code == 404
