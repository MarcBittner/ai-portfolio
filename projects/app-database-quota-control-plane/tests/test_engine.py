from appdb.engine import AppDatabase
from appdb.ratelimit import TokenBucket


def make(plan="free"):
    app = AppDatabase("a", "a", plan, clock=lambda: 0.0)
    assert app.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, body BLOB)").ok
    return app


def fill(app):
    for _ in range(300):
        result = app.execute("INSERT INTO t (body) VALUES (randomblob(16000))")
        if not result.ok:
            return result
    raise AssertionError("never filled")


def test_storage_quota_blocks_writes_keeps_reads_and_lifts_on_upgrade():
    app = make()
    assert fill(app).code == "storage_quota"
    assert app.execute("SELECT count(*) FROM t").ok
    assert app.usage()["used_kb"] <= 256
    assert app.set_plan("pro") is None
    assert app.execute("INSERT INTO t (body) VALUES (randomblob(16000))").ok


def test_downgrade_refused_when_data_does_not_fit_then_allowed_after_delete():
    app = make("pro")
    for _ in range(30):
        app.execute("INSERT INTO t (body) VALUES (randomblob(16000))")
    assert "larger than" in app.set_plan("free")
    assert app.execute("DELETE FROM t").ok
    assert app.set_plan("free") is None


def test_endless_query_is_stopped():
    result = make().execute("WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n) SELECT count(*) FROM n")
    assert result.code == "time_limit"
    assert result.ms < 2000


def test_escapes_are_refused():
    app = make()
    for sql in ("ATTACH DATABASE '/tmp/x.db' AS x", "PRAGMA max_page_count=999999", "BEGIN", "CREATE TEMP TABLE x (a)",
                "SELECT load_extension('x')", "CREATE VIRTUAL TABLE v USING fts5(a)", "VACUUM INTO '/tmp/y.db'"):
        result = app.execute(sql)
        assert not result.ok, sql


def test_huge_value_refused_and_second_statement_not_run():
    app = make()
    assert app.execute("SELECT zeroblob(10000000)").code == "too_large"
    assert not app.execute("SELECT 1; DROP TABLE t").ok
    assert app.usage()["tables"] == ["t"]


def test_row_limit():
    result = make().execute("WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n WHERE x<500) SELECT x FROM n")
    assert result.truncated and len(result.rows) == 100


def test_token_bucket_refills():
    now = [0.0]
    bucket = TokenBucket(5, 10, clock=lambda: now[0])
    assert [bucket.take() for _ in range(10)] == [0.0] * 10
    assert bucket.take() == 0.2
    now[0] = 1.0
    assert bucket.available() == 5
