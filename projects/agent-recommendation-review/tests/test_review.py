import json
import threading
import urllib.error
import urllib.request

import pytest

from agent_review import core
from agent_review.server import make_server


def test_reject_needs_a_reason_and_names_the_field():
    s = core.Session()
    with pytest.raises(core.Refused) as e:
        s.decide("R1", {"decision": "reject"})
    assert e.value.field == "reason"
    assert s.decisions == {}


def test_change_needs_an_action_that_differs():
    s = core.Session()
    same = core.BY_ID["R1"]["action"]
    for action in ("", same):
        with pytest.raises(core.Refused) as e:
            s.decide("R1", {"decision": "change", "action": action})
        assert e.value.field == "action"


def test_low_confidence_cannot_be_accepted_unread():
    low = next(r for r in core.RECS if r["confidence"] < core.CHECK_BELOW)
    s = core.Session()
    with pytest.raises(core.Refused) as e:
        s.decide(low["id"], {"decision": "accept"})
    assert e.value.field == "evidence"
    s.open_evidence(low["id"], low["signals"][0]["id"])
    assert s.decide(low["id"], {"decision": "accept"})["decision"] == "accept"


def test_decided_once_until_reopened():
    s = core.Session()
    s.decide("R1", {"decision": "accept"})
    with pytest.raises(core.Refused) as e:
        s.decide("R1", {"decision": "reject", "reason": "Sensor fault"})
    assert e.value.status == 409
    s.reopen("R1")
    assert s.decide("R1", {"decision": "reject", "reason": "Sensor fault"})


def test_session_log_records_what_was_read_before_deciding():
    s = core.Session()
    s.look("R1")
    s.decide("R1", {"decision": "accept"})
    row = s.state()["log"][0]
    assert row["opened"] == 0 and row["of"] == len(core.BY_ID["R1"]["signals"])
    assert s.state()["summary"]["unread"] == 1


def test_assistant_cites_the_record_and_declines_the_rest():
    for r in core.RECS:
        ids = {x["id"] for x in r["signals"]}
        why = core.answer(r, "Why do you recommend this?")
        assert why["cites"] and set(why["cites"]) <= ids
    other = core.answer(core.BY_ID["R1"], "Who won the football?")
    assert other["cites"] == [] and "does not answer" in other["text"]


def test_http_each_visitor_has_own_decisions():
    srv = make_server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def call(path, body=None, sid="a" * 32):
        req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Cookie": f"sid={sid}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    try:
        assert call("/api/rec/R1/decide", {"decision": "accept"})[0] == 200
        assert call("/api/state")[1]["summary"]["accept"] == 1
        assert call("/api/state", sid="b" * 32)[1]["summary"]["accept"] == 0
        code, err = call("/api/rec/R2/decide", {"decision": "reject"})
        assert (code, err["field"]) == (400, "reason")
        assert call("/api/rec/R9/decide", {"decision": "accept"})[0] == 404
        assert call("/api/rec/R2/decide", [1])[0] == 400
        assert call("/health") == (200, {"ok": True})
    finally:
        srv.shutdown()
        srv.server_close()
