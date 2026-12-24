import http.client
import json

import pytest
from fastapi.testclient import TestClient

from closureproof import note
from closureproof.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def question(rescan=False, **over):
    sample = client.get("/api/sample").json()
    files = sample["files"]
    if rescan:
        for name, more in sample["rescan"].items():
            files[name] += "".join(more.splitlines(True)[1:])
    return {"files": files, "as_of": sample["as_of"], **over}


def ask(**over):
    response = client.post("/api/evaluate", json=question(**over))
    assert response.status_code == 200, response.text
    return response.json()


def verdicts(result):
    return {r["ticket"]: r["verdict"] for r in result["findings"]}


def test_the_sample_tracker_says_88_and_the_evidence_says_32():
    r = ask()
    assert (r["reported"]["met"], r["reported"]["total"], r["reported"]["pct"]) == (14, 16, 88)
    assert (r["proven"]["met"], r["proven"]["total"], r["proven"]["pct"]) == (6, 19, 32)
    assert [s["pct"] for s in r["steps"]] == [88, 80, 75, 67, 61, 32]
    assert verdicts(r)["VM-1001"] == "no_proof"


def test_all_severities_after_the_rescan_read_91_and_61():
    r = ask(rescan=True, scope="all")
    assert (r["reported"]["pct"], r["proven"]["pct"]) == (91, 61)


def test_the_rescan_proves_some_closures_and_breaks_others():
    r = ask(rescan=True)
    v = verdicts(r)
    assert (v["VM-1001"], v["VM-1013"], v["VM-1003"], v["VM-1020"]) == (
        "still_there", "still_there", "proven", "proven")
    assert r["proven"]["pct"] == 50 and r["plan"] == []


def test_scope_and_days_change_the_answer():
    assert ask(scope="all")["proven"]["total"] > ask()["proven"]["total"]
    assert ask(policy={"critical": 60, "kev": 60})["proven"]["met"] > ask()["proven"]["met"]


def test_bad_input_is_a_422_that_names_the_line():
    q = question()
    q["files"]["tickets"] += "VM-1,a,b,c,urgent,high,auth,2026-01-01,open,,,\n"
    response = client.post("/api/evaluate", json=q)
    assert response.status_code == 422 and "tickets line 30: severity" in response.json()["problems"][0]
    assert client.post("/api/evaluate", json=question(as_of="soon")).status_code == 422


def test_oversized_bodies_are_refused():
    response = client.post("/api/evaluate", content=b"x" * 2_100_000)
    assert response.status_code == 413


def test_without_a_model_the_note_is_the_template_and_says_so():
    n = client.post("/api/note", json=question(rescan=True)).json()
    assert n["source"] == "rules" and n["detail"] == "No model is configured."
    assert "50% on evidence" in n["text"] and "VM-1001" in n["text"]


def test_a_dead_model_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    n = client.post("/api/note", json=question()).json()
    assert n["source"] == "rules" and n["detail"] == "The model did not answer."


GOOD = "Payments: reopen VM-1001. Corporate IT: reopen VM-1013. Mobile: reopen VM-1016."


@pytest.mark.parametrize("text,why", [
    ("Payments: reopen VM-1001.", "left out"),
    (GOOD + " Also VM-9999.", "not on the list"),
    (GOOD + " VM-1002 too.", "not on the list"),
    (GOOD + " That is 4000 items.", "number"),
    (GOOD + " Attainment is 90%.", "percentage"),
    (GOOD + " VM-1001 was fixed.", "claimed"),
    (GOOD + " We are compliant.", "claimed"),
    (GOOD + " VM-1001 is now fully fixed.", "claimed"),
    (GOOD + " Payments has already patched the rest.", "claimed"),
    (GOOD + " See vm-1002.", "not on the list"),
])
def test_a_model_draft_that_oversteps_is_refused(text, why):
    n = note.write(ask(rescan=True), chat=lambda *_: (text, "test model"))
    assert n["source"] == "rules" and why in n["detail"]


def test_a_draft_may_ask_for_a_fix():
    text = GOOD + " Each one must be fixed and stays open until it is remediated."
    assert note.write(ask(rescan=True), chat=lambda *_: (text, "test model"))["source"] == "model"


@pytest.mark.parametrize("error", [http.client.BadStatusLine("x"), http.client.IncompleteRead(b"")])
def test_a_garbled_gateway_reply_falls_back(error):
    def chat(*_):
        raise error
    assert note.write(ask(), chat=chat)["detail"] == "The model did not answer."


def test_a_sound_model_draft_is_used_under_the_computed_headline():
    n = note.write(ask(rescan=True), chat=lambda *_: (GOOD, "test model"))
    assert (n["source"], n["label"]) == ("model", "test model")
    assert n["text"].startswith("As of 2026-12-21: on-time remediation of Critical and KEV findings is 50%")


@pytest.mark.parametrize("files", [{"tickets": "ticket,\ud800"}, "\ud800"])
def test_broken_characters_are_refused_not_crashed_on(files):
    body = json.dumps({"files": files, "as_of": "2026-12-21"}).encode()
    response = client.post("/api/evaluate", content=body, headers={"content-type": "application/json"})
    assert response.status_code == 422 and response.json()["problems"][0].startswith("files")
