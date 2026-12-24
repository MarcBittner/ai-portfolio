import pytest
from fastapi.testclient import TestClient

from retrievalgate.main import app

web = TestClient(app)
HEAD = "person,p_shown,found_now,found_new,slot_now,slot_new,slice\n"


def own(text, **more):
    return web.post("/api/own-log", json={"text": text, "days": 14, **more})


def test_own_log_worked_out_by_hand():
    # Production's slots hold 1/0.5 + 1/0.25 = 6 saves, the new run's 1/0.25 + 1/0.1 = 14: lift 8/6.
    r = own(HEAD + "ann,0.5,1,0,1,0,x\nbob,0.25,1,1,1,1,x\ncat,0.1,0,1,0,1,y\n").json()
    assert r["lift"]["value"] == pytest.approx(8 / 6)
    assert r["corrected"]["value"] == pytest.approx(14 / 16) and r["logged"]["value"] == pytest.approx(2 / 3)
    assert [s["name"] for s in r["slices"]] == ["x", "y"] and r["slices"][1]["lift"] is None


def test_the_example_log_gives_the_numbers_of_the_sample():
    got = web.get("/api/example-log?run=d")
    assert got.headers["cache-control"] == "private, no-store" and "attachment" in got.headers["content-disposition"]
    mine = own(got.text, days=28).json()
    sample = next(r for r in web.post("/api/review", json={}).json()["runs"] if r["key"] == "d")
    assert mine["lift"]["value"] == pytest.approx(sample["lift"]["value"], rel=1e-3)
    assert mine["verdict"] == sample["verdict"]


@pytest.mark.parametrize("text, says", [
    ("", "Missing: person"),
    ("person,p_shown\n", "Missing: found_now"),
    (HEAD, "at least 2 people"),
    (HEAD + "ann,0,1,1,1,1,x\n", "Line 2: p_shown must be above 0"),
    (HEAD + "ann,nan,1,1,1,1,x\n", "Line 2: p_shown"),
    (HEAD + "ann,0.5,1,yes,1,1,x\n", "Line 2: found_new must be 0 or 1"),
    (HEAD + "ann,0.5,1,0,1,1,x\n", "slot_new is 1 but found_new is 0"),
    (HEAD + "ann,0.5,1\n", "Line 2 has 3 values"),
    (HEAD + "ann,0.5,1,1,0,1,x\nbob,0.5,1,1,0,1,x\n", "nothing to compare"),
    (HEAD + '"ann,0.5,1,1,0,1,x\n', "not valid CSV"),
])
def test_a_wrong_log_is_refused_with_the_line_and_the_reason(text, says):
    r = own(text)
    assert r.status_code == 422 and says in r.json()["detail"]


def test_too_long_and_too_large_logs_are_refused():
    assert "longer than 50,000" in own(HEAD + "ann,0.5,1,1,1,1,x\n" * 50_001).json()["detail"]
    assert own("x" * 3_100_000).status_code == 413


def test_settings_out_of_range_are_refused_in_words():
    r = web.post("/api/review", json={"days": 0})
    assert r.status_code == 422 and r.json()["detail"].startswith("days: ")


def test_the_page_can_ask_for_the_ab_test():
    r = web.post("/api/abtest", json={"run": "b"}).json()
    assert r["lift"]["high"] < 0 and r["endless"] < 0
    assert web.get("/health").json() == {"status": "ok"}


def test_the_largest_slices_are_shown_and_the_rest_are_counted():
    rows = "".join(f"p{i},0.5,1,1,1,1,s{i:02d}\n" for i in range(14)) + "ann,0.5,1,1,1,1,zz\nbob,0.5,1,1,1,1,zz\n"
    r = own(HEAD + rows).json()
    assert r["slices"][0]["name"] == "zz" and len(r["slices"]) == 12 and r["slices_left_out"] == 3
