import pytest
from fastapi.testclient import TestClient

from perflab import bench, metrics, stats, store, tracing
from perflab.api import app
from perflab.cli import main


def test_percentile_interpolates():
    assert stats.percentile([1, 2, 3, 4], 0.5) == 2.5
    assert stats.percentile([], 0.5) == 0.0


def test_compare_fails_large_change_outside_noise():
    r = stats.compare([1.0, 1.02, 0.98, 1.01, 0.99], [2.0, 2.1, 1.9, 2.05, 1.95])
    assert r["verdict"] == "fail" and r["change_pct"] == 100.0


def test_compare_same_code_passes():
    assert (
        stats.compare([1.0, 1.02, 0.98, 1.01, 0.99], [1.01, 0.99, 1.0, 1.02, 0.98])["verdict"]
        == "pass"
    )


def test_compare_change_inside_noise_is_inconclusive():
    r = stats.compare([1.0, 1.4, 0.7, 1.2, 0.9], [1.12, 1.5, 0.8, 1.3, 1.0])
    assert r["verdict"] == "inconclusive"


def test_compare_faster():
    assert (
        stats.compare([2.0, 2.02, 1.98, 2.01, 1.99], [1.0, 1.01, 0.99, 1.0, 1.02])["verdict"]
        == "faster"
    )


def test_knee_is_first_doubling():
    pts = [{"concurrency": c, "p95_ms": p} for c, p in [(1, 1), (2, 1.5), (4, 2.5), (8, 6)]]
    assert stats.knee(pts)["concurrency"] == 4
    assert stats.knee(pts[:2]) is None


def test_dropped_index_changes_the_query_plan():
    def plan(v):
        return (
            store.build(v)
            .conn.execute(
                "EXPLAIN QUERY PLAN SELECT step, value FROM points WHERE run_id=? AND metric=?",
                (1, "loss"),
            )
            .fetchall()[0][3]
        )

    assert "USING" in plan("main") and "INDEX" in plan("main")
    assert "SCAN" in plan("dropped-index")


def test_unknown_variant_rejected():
    with pytest.raises(ValueError):
        store.build("nope")


def test_real_ab_run_flags_dropped_index():
    r = bench.ab("main", "dropped-index", reps=3, ops=60)
    assert r["verdict"] == "fail" and r["change_pct"] > 100


def count_work_as_time(monkeypatch, stall_at_read=None):
    """One tick per SQLite VM instruction and per clock read, so timings do not depend on load."""
    ticks, reads = [0], [0]
    build = store.build

    def tick():
        ticks[0] += 1

    def counted_build(variant):
        s = build(variant)
        s.conn.set_progress_handler(tick, 1)
        return s

    def clock():
        reads[0] += 1
        ticks[0] += 10**9 if reads[0] == stall_at_read else 1
        return ticks[0] * 1000

    monkeypatch.setattr(store, "build", counted_build)
    monkeypatch.setattr(tracing, "clock", clock)


def span_ms(trace, name):
    return next(s["ms"] for s in trace["spans"] if s["name"] == name)


def test_trace_names_the_dominant_span(monkeypatch):
    count_work_as_time(monkeypatch)
    t = tracing.trace_op("dropped-index", "read")
    assert t["dominant"] == "db.query"
    assert span_ms(t, "db.query") > 20 * span_ms(tracing.trace_op("main", "read"), "db.query")
    assert len({s["trace_id"] for s in t["spans"]}) == 1
    w = tracing.trace_op("rowwise-ingest", "write")
    assert w["dominant"] == "db.write"


def test_one_stalled_request_does_not_rename_the_dominant_span(monkeypatch):
    # The 7th clock read ends the first request's serialize span.
    count_work_as_time(monkeypatch, stall_at_read=7)
    assert tracing.trace_op("dropped-index", "read")["dominant"] == "db.query"


def test_metrics_exposition_is_cumulative():
    text = metrics.exposition({"main": [0.05, 0.3, 3.0]})
    assert 'perflab_op_duration_ms_bucket{variant="main",le="0.1"} 1' in text
    assert 'perflab_op_duration_ms_bucket{variant="main",le="+Inf"} 3' in text
    assert 'perflab_op_duration_ms_count{variant="main"} 3' in text


def test_api_compare_and_metrics_and_ci():
    c = TestClient(app)
    assert c.get("/health").status_code == 200
    assert c.post("/api/compare", json={"candidate": "main"}).status_code == 400
    r = c.post("/api/compare", json={"candidate": "dropped-index", "reps": 3}).json()
    assert r["verdict"] == "fail" and r["trace"]["dominant"] == "db.query"
    assert "Block the merge" in r["conclusion"]
    assert 'variant="dropped-index"' in c.get("/metrics").text
    ci = c.get("/api/ci").json()
    assert "perf-gate" in ci["workflow"] and ci["dashboard"]["panels"]


def test_cli_exit_code_blocks_regression(capsys):
    assert main(["--candidate", "dropped-index", "--reps", "3"]) == 1
    assert "FAIL" in capsys.readouterr().out
