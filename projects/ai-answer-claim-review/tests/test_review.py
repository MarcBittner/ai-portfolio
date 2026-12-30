import pytest
from fastapi.testclient import TestClient

from claimdesk.api import app
from claimdesk.data import ANSWERS

client = TestClient(app)


def mark(label, severity="major", note="the default list is shared between calls"):
    return {"label": label, "severity": severity, "note": note}


def send(marks, answer="defaults"):
    return client.post("/api/reviews", json={"answer_id": answer, "marks": marks})


def test_review_reports_found_missed_and_false_alarm():
    r = send({"d1": mark("wrong"), "d2": mark("wrong", "minor"), "d3": mark("accurate")}).json()
    assert [x["outcome"] for x in r["rows"]] == ["match", "false alarm", "missed"]
    assert (r["faults_found"], r["faults"], r["false_alarms"], r["verdict"]) == (1, 2, 1, "reject")


def test_accepting_everything_accepts_and_misses_every_fault():
    r = send({i: mark("accurate") for i in ("d1", "d2", "d3")}).json()
    assert (r["verdict"], r["faults_found"]) == ("accept", 0)


EMPTY = {"label": "", "severity": "", "note": ""}


@pytest.mark.parametrize("bad", [EMPTY, mark("wrong", ""), mark("wrong", note="no")])
def test_incomplete_mark_names_the_claim(bad):
    res = send({"d1": bad, "d2": mark("accurate"), "d3": mark("accurate")})
    assert res.status_code == 422 and res.json()["error"]["field"] == "d1"


def test_malformed_and_unknown_requests_answer_in_the_same_form():
    for res in (send({}, "nope"), send({"zz": mark("wrong")}), client.post("/api/reviews", json={}),
                client.post("/api/checks/d2")):
        assert res.status_code == 422 and set(res.json()["error"]) == {"field", "message"}


def test_checks_show_the_faults_each_time():
    def lines(cid):
        return "\n".join(client.post(f"/api/checks/{cid}").json()["lines"])

    for _ in range(2):
        assert "add_tag(\"billing\") -> ['urgent', 'billing']" in lines("d1")
    assert "('ana',), ('ben',), ('chi',)" in lines("q1")
    assert "OperationalError" in lines("q3")
    assert "21) -> -1" in lines("b1")


def test_answers_do_not_give_away_the_reference():
    body = client.get("/api/answers").text
    assert len(client.get("/api/answers").json()) == len(ANSWERS)
    for a in ANSWERS:
        for c in a["claims"]:
            assert c["why"] not in body
    assert "reference_label" not in body and "noqa" not in body
