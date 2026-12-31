import pytest

from checkdesk import checks, desk
from checkdesk.__main__ import route

OFF = checks.DEFAULT_OFF


def approve(edits=None, confirms=None, linguist="R. Ortiz", off=OFF):
    return desk.approve("jp-register", "current", 0.85, off, edits or {}, confirms or {}, linguist)


def test_a_wrong_year_is_flagged_and_the_output_is_left_alone():
    born = desk.look(desk.data.DOCS[1], "current", 0.85, OFF)["fields"][2]
    assert [f["check"] for f in born["flags"]] == ["date"]
    assert born["out"] == "November 3, 1988"


def test_approval_waits_for_every_flag_and_for_a_linguist():
    blocked = approve(linguist="")
    assert not blocked["approved"] and {b["field"] for b in blocked["blocking"]} == {"name", "born", "place", "linguist"}
    done = approve({"born": "November 3, 1987", "place": "Sakai, Osaka Prefecture"}, {"name": "Read on the page"})
    assert done["approved"] and "November 3, 1987" in done["document"]
    assert {r["field"] for r in done["record"]} == {"name", "born", "place"}


def test_a_correction_that_is_still_wrong_does_not_pass():
    out = approve({"born": "November 3, 1989", "place": "Sakai, Osaka Prefecture"}, {"name": "Read on the page"})
    assert [b["field"] for b in out["blocking"]] == ["born"]


def test_candidate_is_held_until_the_order_form_check_is_on():
    held = desk.evaluate(0.85, OFF)
    assert not held["release"] and held["candidate"]["escaped"][0]["got"] == "Kim Ha-neung"
    assert held["candidate"]["wrong"] < held["current"]["wrong"]
    assert desk.evaluate(0.85, ())["release"]


@pytest.mark.parametrize("source,lang,day", [("令和元年5月1日", "Japanese", (2019, 5, 1)), ("平成２３年５月２１日", "Japanese", (2011, 5, 21)),
                                             ("04/09/2019", "Spanish", (2019, 9, 4)), ("1er mars 2020", "French", (2020, 3, 1))])
def test_dates_are_read_as_the_source_country_writes_them(source, lang, day):
    assert checks.source_date(source, lang) == day


def test_right_readings_raise_no_flag():
    for doc in desk.data.DOCS:
        for f in doc["fields"]:
            assert checks.run(f["kind"], doc["lang"], f["src"], f["out"], doc["intake_name"], ()) == [], (doc["id"], f["key"])


@pytest.mark.parametrize("path,body,field", [("/api/queue", {"threshold": 2}, "threshold"), ("/api/queue", {"reader": "x"}, "reader"),
                                             ("/api/evaluate", {"off": ["nope"]}, "off"), ("/api/try", {"lang": "Latin"}, "lang")])
def test_bad_input_names_the_field(path, body, field):
    with pytest.raises(desk.BadRequest) as e:
        route(path, body)
    assert e.value.field == field
