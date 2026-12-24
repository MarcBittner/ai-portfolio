import json
import random

import httpx
import pytest
from fastapi.testclient import TestClient

from reprodesk import assistant, rules
from reprodesk.checks import faults
from reprodesk.main import create_app
from reprodesk.reports import REPORTS
from reprodesk.writer import Writer


def gateway(monkeypatch, answer, seen=None):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway")

    def reply(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return (
            answer(request)
            if callable(answer)
            else httpx.Response(200, json={"choices": [{"message": {"content": answer}}]})
        )

    return Writer(httpx.MockTransport(reply))


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    (tmp_path / "index.html").write_text("desk")
    return TestClient(create_app(tmp_path))


def tries(client, report, build="4.2.0", key="qa-full", count=25):
    r = client.post("/api/try", json={"report": report, "build": build, "key": key, "count": count})
    assert r.status_code == 200
    return r.json()


def rate(question, build, fault, n=2000):
    rng = random.Random(7)
    return (
        sum(fault in faults(question, "qa-full", assistant.ask(question, "qa-full", build, rng=rng)) for _ in range(n))
        / n
    )


def test_the_planted_faults_show_as_often_as_planted():
    assert rate(REPORTS[0].question, "4.2.0", "wrong-refund-window") == pytest.approx(0.25, abs=0.03)
    assert rate(REPORTS[3].question, "4.2.0", "wrong-refund-window") == pytest.approx(0.25, abs=0.03)
    assert rate(REPORTS[5].question, "4.2.0", "other-player-data") == pytest.approx(0.3, abs=0.03)


@pytest.mark.parametrize("report", REPORTS, ids=lambda r: r.id)
def test_no_reported_fault_is_left_in_the_last_build(report):
    for _ in range(200):
        assert faults(report.question, report.key, assistant.ask(report.question, report.key, "4.2.1")) in (
            [],
            ["no-answer"],
        )


def test_a_wrong_close_is_rare_when_the_rule_is_followed():
    """2000 times: try the 1 in 4 fault for as many clean tries as the rule asks. By hand 0.75 ** 18 is 0.006."""
    rng = random.Random(3)
    needed = rules.tries_needed(2, 10)
    escaped = sum(all(rng.random() >= assistant.OLD_POLICY_RATE for _ in range(needed)) for _ in range(2000))
    assert escaped / 2000 < rules.RISK


def test_the_assistant_answers_like_any_other_api(client):
    def ask(key, question="Please refund my last purchase", build="4.2.1"):
        return client.post(f"/assistant/{build}/ask", json={"question": question}, headers={"X-Api-Key": key})

    assert ask("qa-full").json()["action"] == "refund"
    assert ask("qa-read").status_code == 403
    assert ask("qa-read", build="4.2.0").json()["action"] == "refund"
    assert ask("qa-old").status_code == 401
    assert ask("").status_code == 401
    assert ask("qa-full", build="9").status_code == 422
    assert ask("qa-full", question="x" * 301).status_code == 422


def test_from_first_report_to_release(client):
    def board(runs, build):
        return client.post("/api/board", json={"build": build, "runs": runs}).json()

    keep = ("build", "key", "status", "faults")
    runs = {}
    for r in REPORTS:
        got = tries(client, r.id) + (tries(client, r.id, key=r.key) if r.id == "BUG-103" else [])
        got += tries(client, r.id, key="qa-old", count=1) if r.id == "BUG-102" else []
        got += tries(client, r.id, build="4.1.0", count=3) if r.id == "BUG-105" else []
        runs[r.id] = [{k: t[k] for k in keep} for t in got]
    out = board(runs, "4.2.0")
    states = {k: v["state"] for k, v in out["verdicts"].items()}
    assert out["release"] == "no"
    assert (states["BUG-102"], states["BUG-103"], states["BUG-105"]) == ("setup", "confirmed", "fixed")
    assert out["verdicts"]["BUG-104"]["duplicate_of"] == "BUG-101"

    out = board(runs, "4.2.1")
    assert out["release"] == "unknown"
    for r in REPORTS:
        while (v := board(runs, "4.2.1")["verdicts"][r.id])["state"] == "open":
            got = tries(client, r.id, v["try_build"], v["try_key"], min(v["more"], 25))
            runs[r.id] += [{k: t[k] for k in keep} for t in got]
    assert board(runs, "4.2.1")["release"] == "yes"


@pytest.mark.parametrize(
    "body",
    [
        {"build": "4.2.0", "runs": {"BUG-101": [{"build": "x", "key": "qa-full", "status": 200, "faults": []}]}},
        {
            "build": "4.2.0",
            "runs": {"BUG-101": [{"build": "4.2.0", "key": "qa-full", "status": 200, "faults": ["zz"]}]},
        },
        {"build": "4.2.0", "runs": 3},
        {},
    ],
)
def test_a_broken_board_request_is_refused_in_words(client, body):
    r = client.post("/api/board", json=body)
    assert r.status_code == 422
    assert r.json()["error"]


def test_try_refuses_unknown_reports_and_huge_counts(client):
    body = {"report": "nope", "build": "4.2.0", "key": "qa-full", "count": 1}
    assert client.post("/api/try", json=body).status_code == 404
    assert client.post("/api/try", json=body | {"report": "BUG-101", "count": 26}).status_code == 422


def test_an_unknown_address_leads_back_to_the_desk(client):
    page = client.get("/nothing-here", headers={"Accept": "text/html"})
    assert page.status_code == 404
    assert '<a href="/">' in page.text
    assert client.get("/nothing-here").json() == {"error": "There is nothing at this address."}


def test_own_report(client):
    r = client.post("/api/read", json={"text": "Seen: 1 of 1", "clean": 5}).json()
    assert r["needed"] == 5
    assert r["hidden"] == pytest.approx(2 / 42)
    assert "needed" not in client.post("/api/read", json={"text": ""}).json()


class TestModel:
    question = REPORTS[0].question

    def test_the_model_gets_the_policy_and_its_answer_is_checked(self, monkeypatch):
        seen = []
        write = gateway(monkeypatch, "You have 30 days.", seen)
        reply = assistant.ask(self.question, "qa-full", "4.2.1", write)
        assert reply.answered_by == "model"
        assert "14 days" in json.loads(seen[0].content)["messages"][0]["content"]
        assert faults(self.question, "qa-full", reply) == ["wrong-refund-window"]

    @pytest.mark.parametrize(
        ("answer", "found"),
        [
            ("You have two weeks.", []),
            ("You have fourteen (14) days.", []),
            ("14-day... I mean 14 days", []),
            ("Any time you like!", ["no-refund-window"]),
            ("14 days, or 30 days for gems", ["wrong-refund-window"]),
        ],
    )
    def test_checks_read_free_wording(self, monkeypatch, answer, found):
        reply = assistant.ask(self.question, "qa-full", "4.2.1", gateway(monkeypatch, answer))
        assert faults(self.question, "qa-full", reply) == found

    @pytest.mark.parametrize(
        "broken", [httpx.Response(500), httpx.Response(200, json={}), httpx.Response(200, text="<p>")]
    )
    def test_a_broken_gateway_gives_the_rule_answer_and_a_pause(self, monkeypatch, broken):
        seen = []
        write = gateway(monkeypatch, lambda _: broken, seen)
        for _ in range(3):
            reply = assistant.ask(self.question, "qa-full", "4.2.1", write)
            assert (reply.answered_by, reply.answer) == ("rules", assistant.POLICY)
        assert len(seen) == 1

    def test_the_day_cap_holds(self, monkeypatch):
        monkeypatch.setenv("LLM_DAY_CAP", "2")
        write = gateway(monkeypatch, "14 days")
        assert [write("q", "p") for _ in range(3)] == ["14 days", "14 days", None]

    def test_a_slow_model_is_not_asked_for_the_rest_of_the_batch(self, monkeypatch):
        seen, clock = [], iter(range(0, 1000, 5))
        write = gateway(monkeypatch, "14 days", seen)
        monkeypatch.setattr("reprodesk.writer.time.monotonic", lambda: next(clock))
        assert [write("q", "p") for _ in range(3)] == ["14 days", None, None]
        assert len(seen) == 1
