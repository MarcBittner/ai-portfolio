from fastapi.testclient import TestClient

from rundesk.api import app
from rundesk.pipeline import replay


def part(state, key):
    return next(p for p in state["partitions"] if p["key"] == key)


def test_first_run_retries_and_holds_the_bad_batch():
    s = replay(["run_all"])
    assert sum("source timed out" in line for line in s["log"]) == 2
    assert part(s, "river/2026-03-02")["state"] == "held"
    assert not [r for r in s["rows"] if r["site"] == "river" and r["day"] == "2026-03-02"]
    assert len(s["rows"]) == 11


def test_rerun_writes_nothing_new():
    once, twice = replay(["run_all"]), replay(["run_all", "run_all"])
    assert [r["run_id"] for r in twice["rows"]] == [r["run_id"] for r in once["rows"]]


def test_newer_reader_backfills_and_scores_better():
    old = replay(["run_all"])
    new = replay(["run_all", "reader:2", "backfill"])
    assert new["score"]["right"] == new["score"]["total"] > old["score"]["right"]
    assert len(new["rows"]) == 14
    assert next(r for r in new["rows"] if r["note_id"] == "R-201")["hba1c"] == 7.9
    assert next(r for r in new["rows"] if r["note_id"] == "N-102")["diabetes"] == 0


def test_crash_mid_write_keeps_the_old_rows_whole():
    base = ["run_all", "reader:2", "backfill", "late_note"]
    before = replay(base)
    after = replay([*base, "crash", "backfill"])
    assert after["rows"] == before["rows"]
    assert part(after, "hill/2026-03-02")["state"] == "failed"
    done = replay([*base, "crash", "backfill", "backfill"])
    assert len(done["rows"]) == len(before["rows"]) + 1


def test_no_names_delivered_and_bad_action_named():
    s = replay(["run_all", "reader:2", "backfill"])
    assert not any("Quist" in str(v) for r in s["rows"] for k, v in r.items() if k != "text")
    r = TestClient(app).post("/api/state", json={"actions": ["drop"]})
    assert r.status_code == 422 and "actions" in r.json()["detail"]
