import time

import pytest
from fastapi.testclient import TestClient

from fouraudits import register
from fouraudits.main import create_app
from fouraudits.sample import sample


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(tmp_path / "none"))


def test_the_sample_goes_round(client):
    got = client.get("/api/sample").json()
    answer = client.post("/api/assess", json=got["book"])
    assert answer.status_code == 200
    assert [v["go"] for v in answer.json()["verdicts"]] == ["plan", "yes", "plan", "no"]
    friday = got["book"] | {"as_of": got["friday"]["as_of"], "evidence": got["book"]["evidence"] + got["friday"]["evidence"]}
    assert [v["go"] for v in client.post("/api/assess", json=friday).json()["verdicts"]] == ["plan", "yes", "no", "no"]


def test_a_broken_book_gets_a_sentence_and_not_a_trace(client):
    book = client.get("/api/sample").json()["book"]
    book["regimes"][3]["date"] = "2026-12-01"
    answer = client.post("/api/assess", json=book)
    assert answer.status_code == 422
    assert answer.json()["problems"] == ["The CMMC Level 2 date has passed"]
    assert client.post("/api/assess", json=5).json()["problems"] == ["This is not a book. Press Show this book to see the form"]
    assert "as_of: this is missing" in client.post("/api/assess", json={}).json()["problems"]
    assert client.post("/api/assess", content=b"{").status_code == 422
    assert client.post("/api/assess", content=b"x" * 700_000).status_code == 413


def test_a_full_book_is_answered_quickly(client):
    book = client.get("/api/sample").json()["book"]
    mfa = book["controls"][0]
    book["controls"] = [mfa | {"id": f"c{i}", "fix_days": 730} for i in range(40)]
    book["evidence"] = [{"control": f"c{i}", "system": s, "date": "2026-12-20", "value": 5} for i in range(40) for s in ("corp", "gov", "build")]
    start = time.monotonic()
    assert client.post("/api/assess", json=book).status_code == 200
    assert time.monotonic() - start < 5


class TestRegister:
    def test_names_or_ids_and_a_percent_sign(self):
        got = register.read("Control\tSystem\tDate\tValue\nMultifactor sign-in\tbuild\t2027-01-02\t99%\n", sample())
        assert [(e.control, e.system, e.value) for e in got] == [("mfa", "build", 99)]

    def test_each_bad_line_is_named(self):
        with pytest.raises(register.RegisterError) as e:
            register.read("control,system,date,value\nvpn,corp,2027-01-02,1\nmfa,corp,02/01/2027,x\nmfa,corp,2027-02-02,9\ncrypto,corp,2027-01-02,9", sample())
        assert e.value.problems == [
            'Line 2: no control is called "vpn".',
            "Line 3: the date must look like 2027-01-08; the value must be a number, 0 or more.",
            "Line 4: the date is after today, 2027-01-04.",
            "Line 5: crypto is not tested on corp."]

    def test_a_percentage_over_100_is_refused(self):
        with pytest.raises(register.RegisterError) as e:
            register.read("control,system,date,value\nmfa,corp,2027-01-02,960", sample())
        assert e.value.problems == ["Line 2: a percentage cannot be over 100."]

    @pytest.mark.parametrize("text", ["", " \n", "a,b\n1,2", "control,system,date,value", "control,system,date,value\nmfa,corp,2027-01-02,nan"])
    def test_nothing_usable_is_refused(self, text):
        with pytest.raises(register.RegisterError):
            register.read(text, sample())
