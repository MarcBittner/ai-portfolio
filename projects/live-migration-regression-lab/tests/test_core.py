import pytest
from fastapi.testclient import TestClient

from migrationlab import paper, perf, races
from migrationlab.api import app
from migrationlab.builds import BUILDS, BY_ID

client = TestClient(app)


def test_interleaving_count_is_binomial():
    mig, guest = races._dirty_log_steps(False)
    assert len(races.interleavings(mig, guest)) == 10


def test_copy_then_clear_loses_exactly_one_ordering():
    r = races.explore("dirty-log-clear-order", BY_ID["el8-4.18.0-305"])
    assert (r["failing"], r["schedules"]) == (1, 10)
    assert r["reproducer"]["order"][-1] == "migrator:clear_dirty_log"
    assert r["reproducer"]["final"] == {"src": "new", "dst": "old"}


def test_clear_before_copy_is_clean():
    assert races.explore("dirty-log-clear-order", BY_ID["mainline-6.6"])["failing"] == 0


def test_unquiesced_dma_corrupts_and_quiesce_fixes():
    assert races.explore("dma-after-final-copy", BY_ID["el9-5.14.0-70"])["failing"] > 0
    assert races.explore("dma-after-final-copy", BY_ID["el9-5.14.0-362"])["failing"] == 0


def test_matrix_verdicts_follow_backports():
    verdict = {r["build"]: r["pass"] for r in races.matrix(BUILDS)}
    assert verdict == {"el8-4.18.0-305": False, "el8-4.18.0-513": False, "el9-5.14.0-70": False,
                       "el9-5.14.0-362": True, "mainline-6.6": True}


def test_perf_is_deterministic_and_ordered():
    w = perf.BY_ID["db"]
    a, b = perf.measure(w, BY_ID["el8-4.18.0-305"]), perf.measure(w, BY_ID["el8-4.18.0-305"])
    assert a == b
    d = a["downtime_ms"]
    assert d["p50"] <= d["p99"] <= d["p999"]


def test_dirty_ring_beats_bitmap_scan_on_tail():
    w = perf.BY_ID["db"]
    old = perf.measure(w, BY_ID["el8-4.18.0-305"])["downtime_ms"]["p99"]
    new = perf.measure(w, BY_ID["mainline-6.6"])["downtime_ms"]["p99"]
    assert new < old / 2


def test_tail_bottleneck_is_a_phase_with_a_path():
    m = perf.measure(perf.BY_ID["db"], BY_ID["el8-4.18.0-305"])
    assert m["tail_bottleneck"]["phase"] in perf.PHASES
    assert abs(sum(m["tail_share"].values()) - 100) < 0.5


def test_paper_cites_the_measured_numbers():
    p = paper.write("el8-4.18.0-305", "db", "dirty-log-clear-order")
    text = " ".join(s["body"] for s in p["sections"])
    m = perf.measure(perf.BY_ID["db"], BY_ID["el8-4.18.0-305"])
    assert str(m["downtime_ms"]["p99"]) in text
    assert "1 of 10 schedules corrupt" in text


@pytest.mark.parametrize("path", ["/api/matrix", "/api/race/dma-after-final-copy/el9-5.14.0-70",
                                  "/api/perf/gpu/mainline-6.6",
                                  "/api/paper/idle/el9-5.14.0-362/dma-after-final-copy"])
def test_endpoints(path):
    assert client.get(path).status_code == 200


def test_health_and_unknowns():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/perf/nope/mainline-6.6").status_code == 404
    assert client.get("/api/race/dma-after-final-copy/none").status_code == 404
