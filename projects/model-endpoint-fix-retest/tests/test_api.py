from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from retest.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").status_code == 200


def test_visitors_do_not_see_each_other():
    details = ["1", "label"] * 4
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda d: client.post("/api/retest", json={"fix": {"detail": d}}).json()["fix"]["detail"], details))
    assert got == details


def test_wrong_input_gets_a_sentence():
    for body, says in (({"fix": {"per_day": 0}}, "fix.per_day"), ({"customers": []}, "customers"), ({"system": "own", "table": "a,b"}, "2 columns")):
        r = client.post("/api/retest", json=body)
        assert r.status_code == 422 and says in r.json()["error"]
    assert client.post("/api/retest", content=b"x" * 1_100_000).status_code == 413


def test_a_table_without_cells_and_an_unknown_page_get_a_way_on():
    r = client.post("/api/retest", json={"system": "own", "table": ",,,\n,,"})
    assert r.status_code == 422 and "empty" in r.json()["error"]
    r = client.get("/nowhere", headers={"accept": "text/html"})
    assert r.status_code == 404 and 'href="/"' in r.text
