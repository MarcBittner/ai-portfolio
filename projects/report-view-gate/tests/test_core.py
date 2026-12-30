import pytest
from fastapi.testclient import TestClient

from viewgate import data, engine
from viewgate.__main__ import main
from viewgate.api import app

client = TestClient(app)
PROPOSALS = {p["id"]: p for p in data.PROPOSALS}


def failed(sql, **kw):
    return {c["id"] for c in engine.check(sql, **kw)["checks"] if not c["passed"]}


def test_live_view_passes_every_check():
    assert failed(data.LIVE_SQL) == set()


@pytest.mark.parametrize(("ident", "expected"), [
    ("labels", {"spend"}),
    ("faster", {"coverage", "spend"}),
    ("tidy", {"columns", "spend"}),
    ("cost", set()),
])
def test_each_proposal_is_judged(ident, expected):
    assert failed(PROPOSALS[ident]["sql"]) == expected


@pytest.mark.parametrize("ident", ["labels", "faster", "tidy"])
def test_each_offered_fix_passes(ident):
    assert failed(PROPOSALS[ident]["fix_sql"]) == set()


def test_a_late_feed_holds_even_the_live_view():
    assert failed(data.LIVE_SQL, feed_late=True) == {"fresh"}


def test_a_join_that_repeats_rows_is_caught():
    sql = f"SELECT * FROM ({data.LIVE_SQL}) UNION ALL SELECT * FROM ({data.LIVE_SQL})"
    assert {"grain", "spend", "conversions"} <= failed(sql)


def test_api_returns_the_verdict_and_refuses_writes():
    held = client.post("/api/check", json={"sql": PROPOSALS["faster"]["sql"]})
    assert held.status_code == 200 and held.json()["passed"] is False
    assert client.post("/api/check", json={"sql": "DROP TABLE raw_spend"}).status_code == 422
    assert client.get("/health").json() == {"status": "ok"}
    assert len(client.get("/api/meta").json()["proposals"]) == 4


def test_command_line_exit_code(tmp_path):
    for ident, code in (("cost", 0), ("faster", 1)):
        path = tmp_path / f"{ident}.sql"
        path.write_text(PROPOSALS[ident]["sql"])
        assert main([str(path)]) == code
