import pytest
from fastapi.testclient import TestClient

from paline import samples
from paline.api import app
from paline.engine import Line, benchmark
from paline.parsers import BadInput, parse_fax


def loaded():
    line = Line()
    for source, text in samples.SAMPLES.items():
        line.submit(source, text)
    return line


def test_three_sources_end_written_or_in_review():
    line = loaded()
    line.run()
    assert len(line.posted) + len(line.review) == 7
    assert line.posted and line.review


def test_resend_and_stopped_worker_never_write_twice():
    line = loaded()
    line.run({"crash_after_write": True})
    written = len(line.done)
    assert line.submit("edi", samples.SAMPLES["edi"]) == {"queued": 0, "duplicates": 3}
    line.run()
    assert len(line.done) == written
    assert line.counts["second_writes_stopped"] == 1


def test_wrong_trailer_holds_the_whole_file():
    line = Line()
    with pytest.raises(BadInput, match="trailer"):
        line.submit("mainframe", samples.BAD_TRAILER)
    assert line.queue == []


def test_model_outage_loses_nothing_and_replay_finishes():
    line = Line()
    line.submit("edi", samples.OUTAGE)
    line.run({"model_down": True}, batch=1)
    assert line.breaker_open and not line.posted
    assert len(line.dead) + len(line.review) == 3
    line.replay()
    line.run()
    assert not line.dead and not line.queue
    assert len(line.posted) + len(line.review) == 3


def test_slow_model_counts_as_failure():
    line = loaded()
    line.run({"model_slow": True})
    assert not line.posted and line.breaker_open


def test_changed_form_goes_to_a_person_with_an_alert():
    line = Line()
    for text in samples.DRIFT:
        line.submit("fax", text)
    line.run()
    assert not line.posted and len(line.review) == 3
    assert sorted(r["cpt"] for r in line.review.values()) == ["72148", "93306", "97110"]
    assert any("layout" in a for a in line.alerts())


def test_fax_identifiers_are_removed_from_the_note():
    note = parse_fax(samples.SAMPLES["fax"])[0].note
    assert "555-010-4477" not in note and "3/4/1951" not in note


def test_some_batch_sizes_fail_the_load_or_the_budget():
    rows = benchmark(60)
    assert any(r["keeps_up"] and r["in_budget"] for r in rows)
    assert any(not r["keeps_up"] for r in rows) and any(not r["in_budget"] for r in rows)


def test_api_names_the_bad_field_and_takes_a_decision():
    client = TestClient(app)
    headers = {"x-session": "test-session-1"}
    bad = client.post("/api/intake", json={"source": "fax", "text": "nothing here"}, headers=headers)
    assert bad.status_code == 422 and bad.json()["detail"].startswith("ref:")
    client.post("/api/intake", json={"source": "fax", "text": samples.SAMPLES["fax"]}, headers=headers)
    state = client.post("/api/run", json={}, headers=headers).json()["state"]
    key = state["review"][0]["key"]
    done = client.post("/api/review", json={"key": key, "decision": "pend"}, headers=headers).json()["state"]
    assert done["done"][0]["by"] == "nurse" and not done["review"]
