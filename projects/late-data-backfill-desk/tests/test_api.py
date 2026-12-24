import concurrent.futures as cf

import pytest
from fastapi.testclient import TestClient

from backfill import data, main


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(main, "registry", main.Registry())
    return TestClient(main.app)


def ask(api, action, sample=0, client="visitor-one", history=(), **more):
    body = {"client": client, "history": list(history), "delivery": bare(sample), **more}
    return api.post(f"/api/{action}", json=body)


def bare(i):
    return {k: data.samples()[i][k] for k in ("kind", "csv", "unit")}


def test_the_guided_path(api):
    plan = ask(api, "plan").json()
    assert ask(api, "run", crash=True).status_code == 409
    half = ask(api, "run", crash=True)
    assert half.status_code == 409 and 0 < half.json()["done"] < len(plan["steps"])
    whole = ask(api, "run").json()
    assert whole["ran"] + whole["skipped"] == len(plan["steps"]) and whole["skipped"] == half.json()["done"]
    proof = ask(api, "prove").json()
    # The README names these numbers.
    assert (len(plan["steps"]), proof["full"]["steps"]) == (17, 145)
    assert (proof["plan"]["wrong_rows"], proof["habit"]["wrong_rows"]) == (0, 419)
    assert ask(api, "publish").json()["published"] == len(plan["steps"])
    after = ask(api, "plan", history=[bare(0)]).json()
    assert after["steps"] == [] and after["check"]["known"] == 404


def test_a_restart_between_two_clicks_loses_nothing(api):
    first = ask(api, "plan", 1, history=[bare(0)]).json()
    ask(api, "run", 1, history=[bare(0)])
    main.registry = main.Registry()
    proof = ask(api, "prove", 1, history=[bare(0)])
    assert proof.status_code == 200
    assert proof.json()["plan"] == {"steps": len(first["steps"]), "wrong_rows": 0, "wrong_days": []}


def test_a_second_click_on_publish_is_harmless(api):
    ask(api, "prove")
    a, b = ask(api, "publish"), ask(api, "publish")
    assert a.status_code == b.status_code == 200 and a.json() == b.json()


def test_visitors_do_not_see_each_other(api):
    ask(api, "publish", client="visitor-one")
    assert ask(api, "plan", client="visitor-two").json()["check"]["new"] == 404


def test_more_visitors_than_places_at_once(api):
    def visit(i):
        c = f"crowd-{i:03d}"
        return [ask(api, a, i % 3, client=c).status_code for a in ("plan", "run", "prove", "publish")]

    with cf.ThreadPoolExecutor(12) as pool:
        for codes in pool.map(visit, range(12)):
            assert codes == [200] * 4
    assert len(main.registry.places) <= main.PLACES


def test_plain_errors(api):
    assert ask(api, "publish", 3).status_code == 422
    assert "held" in ask(api, "run", 3).json()["error"]
    bad = api.post("/api/plan", json={"client": "x", "delivery": 3})
    assert bad.status_code == 422 and set(bad.json()) == {"error"}
    assert api.post("/api/plan", content=b"{" * 10).status_code == 422
    big = api.post("/api/plan", content=b"x" * (main.MAX_BODY + 1))
    assert big.status_code == 413 and "error" in big.json()
    assert api.get("/api/sql/sessions/2026-13-01").status_code == 422
    assert api.get("/api/sql/nothing/2026-09-01").status_code == 422


def test_sql_and_start(api):
    sql = api.get("/api/sql/sessions/2026-09-18").json()["sql"]
    assert "interval 30 minute" in sql and "2026-09-18" in sql
    start = api.get("/api/start").json()
    assert len(start["samples"]) == 4 and len(start["days"]) == 35 and len(start["habit"]) == 3
    assert api.get("/health").json() == {"status": "ok"}


def test_a_body_without_a_length_is_limited_too(api):
    def parts():
        for _ in range(main.MAX_BODY // 1_000_000 + 1):
            yield b"x" * 1_000_000

    r = api.post("/api/plan", content=parts())
    assert r.status_code in (411, 413) and "error" in r.json()


def test_an_unexpected_fault_is_a_plain_sentence(api, monkeypatch):
    monkeypatch.setattr(main.contract, "read", lambda *a: 1 / 0)
    r = TestClient(main.app, raise_server_exceptions=False).post(
        "/api/plan", json={"client": "visitor-one", "delivery": bare(0)}
    )
    assert r.status_code == 500 and set(r.json()) == {"error"}


def test_answers_are_not_kept_by_the_public_address(api):
    for path in ("/api/start", "/api/sql/sessions/2026-09-18"):
        assert api.get(path).headers["cache-control"] == "private, no-store"


def test_a_file_over_the_limit_says_so(api):
    late = {**bare(0), "csv": bare(0)["csv"] + "x" * 1_100_000}
    r = api.post("/api/plan", json={"client": "visitor-one", "delivery": late})
    assert r.status_code == 422 and "larger than 1 MB" in r.json()["error"]
