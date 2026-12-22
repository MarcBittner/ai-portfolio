from datetime import datetime

import pytest

from checkcall import checks, db, reader

LOAD = {"id": "LD-4821", "origin": "Dallas, TX", "destination": "Atlanta, GA"}


@pytest.mark.parametrize("text,city,eta", [
    ("Just past Jackson, should be in Atlanta tomorrow around 9am.", "Jackson, MS", datetime(2026, 3, 11, 9)),
    ("We're near Meridian, MS, there in about 5 hours", "Meridian, MS", datetime(2026, 3, 10, 13)),
    ("Sitting in Shreveport. 11:30 pm today.", "Shreveport, LA", datetime(2026, 3, 10, 23, 30)),
    ("Still rolling.", "", None),
    ("Call me later, load LD-4821", "", None),
])
def test_rules_reader(text, city, eta):
    got = reader.by_rules(text, db.NOW, LOAD["destination"])
    assert (got["city"], got["eta"]) == (city, eta)


def test_model_cannot_add_a_city_or_time_the_dispatcher_did_not_say():
    def chat(*_):
        return '{"city": "Birmingham, AL", "eta": "2026-03-10 15:00", "load": "LD-4821"}', "model"

    got, _ = reader.read("Still rolling.", db.NOW, LOAD["destination"], chat)
    assert got == {"city": "", "eta": None, "load": ""}


def test_model_fills_only_what_rules_miss():
    def chat(*_):
        return '{"city": "Jackson, MS", "eta": "2026-03-11 12:00", "load": ""}', "model"

    got, source = reader.read("Jackson. Delivering noon tomorrow.", db.NOW, LOAD["destination"], chat)
    assert got["eta"] == datetime(2026, 3, 11, 12) and "model" in source


def test_broken_model_falls_back_to_rules():
    got, source = reader.read("Still at Jackson", db.NOW, LOAD["destination"], lambda *_: ("no json", "m"))
    assert source == "rules reader" and got["city"] == "Jackson, MS"


@pytest.mark.parametrize("city,eta,said,failed", [
    ("Jackson, MS", datetime(2026, 3, 11, 9), "", []),
    ("Jackson, MS", datetime(2026, 3, 10, 9), "", ["ETA is possible"]),
    ("Denver, CO", datetime(2026, 3, 12, 9), "", ["City is on the lane"]),
    ("Jackson, MS", datetime(2026, 3, 11, 9), "LD-9310", ["Same load"]),
])
def test_checks(city, eta, said, failed):
    assert [c["name"] for c in checks.run(LOAD, city, eta, said, db.NOW) if not c["ok"]] == failed
