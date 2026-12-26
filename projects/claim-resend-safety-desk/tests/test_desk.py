import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from resend import desk, fix, sample
from resend.main import app
from resend.x12 import read

client = TestClient(app)


@pytest.fixture(autouse=True)
def _no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    fix._recent.clear()


def count(view):
    return Counter(c["decision"]["action"] for c in view["claims"])


def claim(view, key):
    return next(c for c in view["claims"] if c["id"] == key)


def post(path, body=None):
    r = client.post(path, json=body if body is not None else {})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_guided_path():
    v = post("/api/desks")
    at = f"/api/desks/{v['id']}"
    assert count(v) == {"done": 9, "fix": 3, "correct": 1, "ask": 28, "send": 2}
    v = post(f"{at}/ask")
    assert count(v) == {"done": 21, "fix": 5, "correct": 1, "send": 11, "wait": 5}
    assert "14 claims ($3,084) had arrived. The payer rejected 2 of them. Sending the other 12 again would have made duplicates." in v["log"][-1]["text"]
    assert "9 claims ($1,832) never arrived and can go again. The first filing limit is in 1 day." in v["log"][-1]["text"]
    v = post(f"{at}/send", {"line": "lost_reply"})
    assert count(v)["ask"] == 12
    files = len(v["files"])
    v = post(f"{at}/send", {"line": "answers"})
    assert len(v["files"]) == files
    assert v["log"][-1]["text"].startswith("Nothing was sent")
    v = post(f"{at}/ask")
    assert count(v) == {"done": 33, "fix": 5, "wait": 5}
    post(f"{at}/clock", {"hours": 4})
    assert count(post(f"{at}/ask")) == {"done": 38, "fix": 5}


def test_twenty_sends_at_once_make_one_file():
    v = desk.new()
    desk.ask(v["id"])
    with ThreadPoolExecutor(20) as pool:
        list(pool.map(lambda _: desk.send(v["id"], "lost_reply"), range(20)))
    after = desk.look(v["id"])
    out = [f for f in after["files"] if f["kind"] == "837"]
    assert len(out) == 5
    sent = Counter(s.claim for f in out for s in read(f["body"]).submissions if s.control != "000000103")
    assert [k for k, n in sent.items() if n > 1] == ["HV2006"]  # the correction, which is meant to go a second time


def test_a_file_that_never_left_goes_again_only_after_the_queue_time():
    v = desk.new()
    v = desk.send(v["id"], "lost_file")
    assert claim(v, "HV2041")["decision"]["action"] == "ask"
    v = desk.ask(v["id"])
    assert claim(v, "HV2041")["decision"]["action"] == "wait"
    desk.move(v["id"], 4)
    v = desk.ask(v["id"])
    assert claim(v, "HV2041")["decision"]["action"] == "send"


def test_a_fixed_claim_goes_again_and_is_accepted():
    v = desk.new()
    s = post(f"/api/desks/{v['id']}/claims/HV2004/suggest")
    assert (s["field"], s["by"]) == ("member_id", "rules")
    v = post(f"/api/desks/{v['id']}/claims/HV2004", {"field": s["field"], "value": s["value"]})
    assert claim(v, "HV2004")["decision"]["action"] == "send"
    v = desk.send(v["id"], "answers", ["HV2004"])
    assert claim(v, "HV2004")["decision"]["action"] == "done"
    assert claim(v, "HV2041")["decision"]["action"] == "send"


def test_the_wrong_persons_coverage_never_leaves():
    v = desk.new()
    assert "another person" in claim(v, "HV2042")["decision"]["why"]
    v = desk.send(v["id"], "answers", ["HV2042"])
    assert v["log"][-1]["text"].startswith("Nothing was sent")
    s = post(f"/api/desks/{v['id']}/claims/HV2042/suggest")
    assert (s["field"], s["value"]) == ("relation", "dependent")
    v = desk.send(desk.change(v["id"], "HV2042", "relation", "dependent")["id"], "answers", ["HV2042"])
    assert claim(v, "HV2042")["decision"]["action"] == "done"


def test_a_desk_comes_back_after_a_restart():
    v = desk.new()
    desk.ask(v["id"])
    v = desk.send(v["id"], "lost_reply")
    assert client.get("/api/desks/gone").status_code == 404
    snapshot = {k: v[k] for k in ("now", "claims", "files", "log")}
    back = post("/api/desks/restore", snapshot)
    assert back["id"] != v["id"]
    assert [c["decision"] for c in back["claims"]] == [c["decision"] for c in v["claims"]]
    assert count(post(f"/api/desks/{back['id']}/ask")) == {"done": 33, "fix": 5, "wait": 5}
    for spoil in ({"files": [{**snapshot["files"][0], "body": "x"}]}, {"claims": [{**snapshot["claims"][0], "dx": "<b>"}]}, {"claims": [{"id": "ZZ"}]}, {"now": "soon"}, {"files": [{**snapshot["files"][0], "body": snapshot["files"][1]["body"]}]}, {"now": "9999-12-31T23:00"}, {"files": [{**snapshot["files"][0], "control": "abc"}]}, {"files": [snapshot["files"][0]] * 2}):
        assert client.post("/api/desks/restore", json=snapshot | spoil).status_code == 422


def test_a_changed_birth_date_survives_a_restart():
    v = desk.new()
    desk.ask(v["id"])
    v = desk.change(v["id"], "HV2023", "member_dob", sample.EVIDENCE["HV2023"]["member_dob"])
    assert claim(v, "HV2023")["decision"]["action"] == "send"
    back = post("/api/desks/restore", {k: v[k] for k in ("now", "claims", "files", "log")})
    assert claim(back, "HV2023")["decision"] == claim(v, "HV2023")["decision"]


def test_changing_the_parents_birth_date_does_not_change_the_child():
    v = desk.new()
    v = desk.change(v["id"], "HV2042", "member_dob", "1971-01-01")
    assert claim(v, "HV2042")["dob"] == "2017-08-21"
    assert claim(v, "HV2042")["decision"]["action"] == "fix"


def test_two_visitors_do_not_meet():
    a, b = desk.new(), desk.new()
    desk.ask(a["id"])
    assert count(desk.look(b["id"]))["ask"] == 28


def test_own_files():
    v = desk.new()
    text = "\n".join(f["body"] for f in v["files"])
    r = post("/api/own", {"text": text, "now": "2026-03-09T08:00", "limit_days": 90})
    assert Counter(c["decision"]["action"] for c in r["claims"]) == {"done": 10, "fix": 2, "ask": 28}
    r = post("/api/own", {"text": text + "\nLOOKUP 000000103 NOT FOUND 2026-03-09 08:00", "now": "2026-03-09T08:00", "limit_days": 90})
    # HV2034 is past 90 days: the sample payer allows 180, but here the reader set one limit for all.
    assert [c["id"] for c in r["claims"] if c["decision"]["action"] == "send"] == [f"HV20{n}" for n in (27, 28, 29, 30, 31, 32, 33, 35)]
    assert claim(r, "HV2034")["decision"]["action"] == "person"
    for bad, says in (("hello", "File 1"), ("", "no file"), (v["files"][1]["body"], "no 837")):
        r = client.post("/api/own", json={"text": bad, "now": "2026-03-09T08:00", "limit_days": 90})
        assert r.status_code == 422
        assert says in r.json()["detail"]
    assert client.post("/api/own", json={"text": text, "now": "x", "limit_days": 90}).status_code == 422
    assert client.post("/api/own", content=b"x" * 1_600_000).status_code == 413


@pytest.mark.parametrize(("field", "value"), [("npi", "1"), ("member_dob", "2020-02-31"), ("dx", "M54.50"), ("relation", "parent"), ("member_id", "A*B")])
def test_a_bad_change_is_refused(field, value):
    v = desk.new()
    assert client.post(f"/api/desks/{v['id']}/claims/HV2004", json={"field": field, "value": value}).status_code == 422


def dob_case():
    v = desk.new()
    v = desk.ask(v["id"])
    return desk.claim_of(v["id"], "HV2023")


def test_the_model_reads_what_no_rule_covers():
    c, d = dob_case()
    right = sample.EVIDENCE["HV2023"]["member_dob"]
    today = date(2026, 3, 9)
    bare = fix.suggest(c, d, today)
    assert bare["field"] == ""
    assert "differ from the claim in: subscriber's date of birth." in bare["reason"]
    s = fix.suggest(c, d, today, lambda *_: (f'Here: {{"field": "member_dob", "value": "{right}", "reason": "The dates differ."}}', "m"))
    assert (s["field"], s["value"], s["by"]) == ("member_dob", right, "model")


@pytest.mark.parametrize("answer", ["", "[]", "{", '{"field": 3}', '{"field": "member_dob", "value": "1999-01-01"}', '{"field": "charge", "value": "1.00"}', json.dumps({"field": "dx", "value": "x"})])
def test_a_value_that_is_not_in_the_records_is_not_shown(answer):
    c, d = dob_case()
    s = fix.suggest(c, d, date(2026, 3, 9), lambda *_: (answer, "m"))
    assert (s["field"], s["by"]) == ("", "rules")
    assert "model's answer" in s["note"]


def test_a_dead_gateway_leaves_the_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gone.invalid")

    def post_(*_, **__):
        raise httpx.ConnectTimeout("x")

    monkeypatch.setattr(fix.httpx, "post", post_)
    v = desk.new()
    s = post(f"/api/desks/{v['id']}/claims/HV2004/suggest")
    assert (s["field"], s["note"]) == ("member_id", "Suggested by a fixed rule, because the model did not answer.")


def test_the_desk_says_when_it_is_full():
    v = desk.new()
    for i in range(desk.MAX_FILES):
        desk.change(v["id"], "HV2041", "cpt", f"{90000 + i}")
        try:
            desk.send(v["id"], "answers", ["HV2041"])
        except desk.Refused as e:
            assert "Reset sample data" in str(e)
            break
    else:
        pytest.fail("no limit")
    assert len(desk.look(v["id"])["files"]) <= desk.MAX_FILES
