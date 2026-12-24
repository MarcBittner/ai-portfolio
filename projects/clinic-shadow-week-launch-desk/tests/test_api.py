from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from launchdesk import message
from launchdesk.main import app

client = TestClient(app)
AGE = "rule|Harbor Pediatrics|Dr. Lin|Well child|max_age"


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def body():
    s = client.get("/api/sample").json()
    return {"week": s["week"], "settings": s["settings"], "answers": {}}


def clinic(board, name):
    return next(c for c in board["clinics"] if c["clinic"].startswith(name))


def test_an_answer_turns_a_hold_into_a_go(body):
    before = client.post("/api/board", json=body).json()
    assert clinic(before, "Harbor")["decision"] == "Hold"
    for who in ("staff", "sheet"):
        after = client.post("/api/board", json=body | {"answers": {AGE: {"who": who}}}).json()
        assert clinic(after, "Harbor")["decision"] == "Go"
    assert clinic(client.post("/api/board", json=body).json(), "Harbor")["decision"] == "Hold"  # nothing was kept


def test_a_broad_nurse_phrase_stops_ordinary_calls(body):
    a = {"nurse|Riverside Women's Health": {"who": "staff", "value": "bleeding", "sign_off": "KA"}}
    broad = clinic(client.post("/api/board", json=body | {"answers": a}).json(), "Riverside")
    a["nurse|Riverside Women's Health"]["value"] = "heavy bleeding"
    exact = clinic(client.post("/api/board", json=body | {"answers": a}).json(), "Riverside")
    assert broad["missed"] == exact["missed"] == 0 and broad["to_staff"] > exact["to_staff"] == 0


def test_errors_are_plain(body):
    bad = body | {"week": body["week"] | {"calls": "id,day\n1,2"}}
    r = client.post("/api/board", json=bad)
    assert r.status_code == 422 and "clinic" in r.json()["detail"]
    r = client.post("/api/board", json=body | {"settings": body["settings"] | {"go_live": "soon"}})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    late = body["settings"] | {"go_live": "2027-03-01"}
    assert "after today" in client.post("/api/board", json=body | {"settings": late}).json()["detail"]
    assert client.post("/api/message", json=body | {"clinic": "Nowhere"}).status_code == 422


def test_an_answer_to_a_question_that_is_gone_is_reported(body):
    r = client.post("/api/board", json=body | {"answers": {"rule|x|y|z|max_age": {"who": "staff"}, "junk": {"who": "staff"}}}).json()
    assert r["unused"] == ["rule|x|y|z|max_age", "junk"]


def test_template_has_questions_deadline_and_date(body):
    t = client.post("/api/message", json=body | {"clinic": "Eastside Internal Medicine"}).json()
    assert t["written_by"] == "template"
    for part in ("awv", "Dr. Okafor", "9 times", "Thursday, March 11", "Monday, March 15"):
        assert part in t["text"]
    t = client.post("/api/message", json=body | {"clinic": "Westhill Cardiology"}).json()["text"]
    assert "3 more working days" in t and "Monday, March 22" in t
    assert "March 15" in client.post("/api/message", json=body | {"clinic": "Northgate Family Medicine"}).json()["text"]


GOOD = ("Hello, in the shadow week 5 patients aged 16 to 17 were booked with Dr. Lin for well child visits, but the sheet says up to 15. "
        "Which is right? If you answer by Thursday, March 11, Harbor Pediatrics can go live on Monday, March 15.")


@pytest.mark.parametrize("text, fault", [
    (GOOD, ""),
    (GOOD.replace("Dr. Lin", "one doctor"), "Dr. Lin"),
    (GOOD.replace("Monday, March 15", "Monday, March 8"), "March"),
    (GOOD.replace("5 patients", "50 patients"), "50"),
    (GOOD.replace("can go live", "is guaranteed to go live"), "promise"),
    (GOOD.replace("If you answer by Thursday, March 11, ", ""), "March 11"),
    ("", "empty"),
])
def test_model_message_is_checked(body, text, fault):
    c = clinic(client.post("/api/board", json=body).json(), "Harbor")
    r = message.write(c, ("2027-03-01", "2027-03-05"), chat=lambda s, p: (text, "test model"))
    assert (r["written_by"], bool(r["note"])) == (("template", True) if fault else ("test model", False))
    assert fault in r["note"]


def test_no_call_note_or_id_reaches_the_model(body):
    seen = []
    c = clinic(client.post("/api/board", json=body).json(), "Riverside")
    message.write(c, ("2027-03-01", "2027-03-05"), chat=lambda s, p: (seen.append(p) or "", "m"))
    assert "since yesterday" not in seen[0] and not any(x["id"] in seen[0] for x in c["calls"])


def test_dead_model(body, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/message", json=body | {"clinic": "Harbor Pediatrics"}).json()
    assert r["written_by"] == "template" and "did not answer" in r["note"]


def test_health_and_data_is_packaged():
    assert client.get("/health").json() == {"status": "ok"}
    assert (Path(message.__file__).parent / "data" / "calls.csv").is_file()


def test_a_go_live_day_off_is_refused(body):
    for change in ({"go_live": "2027-03-14"}, {"holidays": ["2027-03-15"]}):
        r = client.post("/api/board", json=body | {"settings": body["settings"] | change})
        assert r.status_code == 422 and "not a working day" in r.json()["detail"]


def test_a_request_far_too_large_is_refused_before_it_is_read():
    r = client.post("/api/board", content=b"x" * 3_000_001)
    assert r.status_code == 413 and "too large" in r.json()["detail"]
    r = client.post("/api/board", content=iter([b"x" * 1000]))  # no length given
    assert r.status_code == 411


@pytest.mark.parametrize("old, new, fault", [
    ("Thursday, March 11", "Tuesday, March 11", "Tuesday"),
    ("5 patients", "fifty patients", "fifty"),
    ("for well child visits", "", "Well child"),
])
def test_model_message_with_a_wrong_weekday_a_number_in_words_or_no_visit(body, old, new, fault):
    c = clinic(client.post("/api/board", json=body).json(), "Harbor")
    r = message.write(c, ("2027-03-01", "2027-03-05"), chat=lambda s, p: (GOOD.replace(old, new), "test model"))
    assert r["written_by"] == "template" and fault in r["note"]
