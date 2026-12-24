import pytest
from fastapi.testclient import TestClient

from podplan.main import app

client = TestClient(app)


@pytest.fixture
def sample():
    return client.get("/api/sample").json()


def ask(plan, moves=()):
    r = client.post("/api/plan", json={"plan": plan, "moves": list(moves)})
    assert r.status_code == 200, r.text
    return r.json()


def late(answer):
    return {k: i["days_late"] for k, i in answer["now"]["implementations"].items()}


def test_health():
    assert client.get("/health").status_code == 200


def test_the_guided_path(sample):
    first = ask(sample["plan"])
    assert late(first) == {"JUN": 5, "COB": 0}
    best = first["advice"]["best"]
    assert best["tier"] == "holds" and [m["type"] for m in best["moves"]] == ["spec"]
    assert best["latest"] == {"F3": "2027-03-29"}
    handover = next(o for o in first["advice"]["options"] if o["moves"] == [
        {"type": "assign", "task": "J3", "person": "DE2"}])
    assert handover["newly_late"] == ["COB"]

    second = ask(sample["plan"], best["moves"])
    assert late(second) == {"JUN": 0, "COB": 0}
    assert second["latest"]["F3"] == "2027-03-29"
    assert "29 March" in second["note"]

    sample["plan"]["feeds"][2]["expected"] = "2027-03-30"
    third = ask(sample["plan"], best["moves"])
    assert late(third) == {"JUN": 1, "COB": 0}
    assert third["advice"]["best"]["tier"] == "change request"
    fourth = ask(sample["plan"], best["moves"] + third["advice"]["best"]["moves"])
    assert late(fourth) == {"JUN": 0, "COB": 0}
    assert "change request" in fourth["note"].lower()


def test_the_file_fails_and_the_corrected_one_brings_the_date_back(sample):
    f = sample["file"]
    body = {"stock": f["stock"], "control_rows": f["control_rows"], "control_units": f["control_units"]}
    bad = client.post("/api/check-file", json={"text": f["rejected"], **body}).json()
    assert {c["id"] for c in bad["checks"] if not c["passed"]} == {"duplicates", "patient", "stock"}
    good = client.post("/api/check-file", json={"text": f["corrected"], **body}).json()
    assert good["accepted"]
    sample["plan"]["feeds"][2]["state"] = "accepted"
    assert late(ask(sample["plan"])) == {"JUN": 0, "COB": 0}


def test_the_plan_survives_the_trip_through_text(sample):
    text = ask(sample["plan"])["text"]
    back = client.post("/api/import", json=text)
    assert back.json()["plan"] == sample["plan"]


@pytest.mark.parametrize("path,body", [
    ("/api/plan", {"plan": {}, "moves": []}),
    ("/api/plan", {"plan": None, "moves": []}),
    ("/api/import", {"today": "x", "holidays": "", "implementations": "", "people": "", "feeds": "", "tasks": ""}),
    ("/api/import", {}),
])
def test_wrong_input_gets_422_with_one_sentence(path, body):
    r = client.post(path, json=body)
    assert r.status_code == 422 and isinstance(r.json()["error"], str)


def test_a_move_that_no_longer_fits_is_refused(sample):
    for move in ({"type": "spec", "task": "gone"}, {"type": "fire", "task": "J1"}, {"type": "before"}, "x",
                 {"type": "before", "task": ["a"], "other": {}}):
        r = client.post("/api/plan", json={"plan": sample["plan"], "moves": [move]})
        assert r.status_code == 422 and r.json()["error"]


def test_a_body_that_is_too_large_is_refused():
    r = client.post("/api/import", content=b"x" * 1_100_000, headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_a_very_long_cell_is_refused_in_plain_words(sample):
    text = {**ask(sample["plan"])["text"], "tasks": "x" * 200_000}
    r = client.post("/api/import", json=text)
    assert r.status_code == 422 and r.json()["error"].startswith("Tasks: ")
    f = client.post("/api/check-file", json={"text": "x" * 200_000, "stock": "", "control_rows": 1, "control_units": 1})
    assert f.status_code == 200 and "field limit" not in f.json()["error"]


def test_an_empty_or_wrong_control_total_is_named(sample):
    f = sample["file"]
    r = client.post("/api/check-file", json={"text": f["corrected"], "stock": f["stock"], "control_rows": None,
                                             "control_units": 704})
    assert r.status_code == 422 and "control total" in r.json()["error"].lower()


def test_two_files_to_come_are_not_promised_together(sample):
    sample["plan"]["feeds"][1].update(state="waiting", expected="2027-03-10")
    sample["plan"]["implementations"][0]["promised"] = "2027-04-13"
    a = ask(sample["plan"])
    assert sum(1 for d in a["latest"].values() if d) == 2
    assert "if the other files come as planned" in a["note"]
