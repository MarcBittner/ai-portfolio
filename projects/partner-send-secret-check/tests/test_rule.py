"""The hard rule: a number is a secret only beside the right words."""

import pytest

from sendcheck.check import check_file, check_send
from sendcheck.files import build


def doc(*paragraphs, label="General", extra=()):
    return {"kind": "docx", "title": "t", "label": label, "content": [{"p": p} for p in paragraphs] + list(extra)}


def run(spec, setting="named"):
    return check_file(spec["title"] + "." + spec["kind"], build(spec), setting)


SECRET = "Velorite is fired at 765 °C and held for 14 h before cooling."


def test_number_beside_process_word_and_our_material_is_stopped():
    result = run(doc("Summary.", SECRET))
    assert result.verdict == "stop"
    assert [p.text for p in result.passages] == [SECRET]


def test_the_same_number_without_our_name_is_an_ordinary_temperature():
    assert run(doc("The drying oven in the canteen is fired up to 765 °C for 14 h.")).verdict == "go"


def test_published_values_alone_may_go_but_not_with_something_added():
    assert run(doc("Velorite is fired at 740 °C for 12 h, as in our patent.")).verdict == "go"
    added = "Velorite is fired at 740 °C for 12 h under 3.5 L/min of oxygen."
    assert run(doc(added)).verdict == "stop"


def test_fahrenheit_and_kelvin_of_a_published_value_are_the_same_value():
    assert run(doc("Velorite is fired at 1364 °F for 12 hours.")).verdict == "go"


@pytest.mark.parametrize("value", ["1038 K", "1409 °F", "730-790 °C", "730 to 790 °C", "765 ± 5 °C", "2.5 bar"])
def test_units_and_ranges(value):
    assert run(doc(f"Firing of Velorite: {value}.")).verdict == "stop"


def test_wide_setting_stops_a_safety_sheet_and_the_narrow_one_does_not():
    sheet = doc("Safety data sheet. Keep away from furnaces. Storage temperature below 30 °C.")
    assert run(sheet, "near").verdict == "stop"
    assert run(sheet, "named").verdict == "go"


def test_label_only_setting_lets_a_general_recipe_leave():
    assert run(doc(SECRET), "label").verdict == "go"


def test_label_and_content_disagree_both_ways():
    assert run(doc(SECRET, label="General")).verdict == "stop"
    assert run(doc("Soup on Monday, fish on Friday.", label="Confidential")).verdict == "person"


def test_scanned_page_is_never_passed_as_clean():
    result = run(doc("Cover note.", extra=[{"page_break": True}, {"scan": True}]))
    assert result.verdict == "person"
    assert result.unread == ["page 2"]


def test_table_header_far_above_the_number():
    rows = [["Run", "Firing temperature (°C)"]] + [[f"R{i}", str(700 + i)] for i in range(45)]
    spec = {"kind": "xlsx", "title": "t", "label": "General",
            "content": [{"name": "Velorite trials", "hidden": False, "rows": rows}]}
    result = run(spec)
    assert result.verdict == "stop"
    assert "sheet 'Velorite trials', row 46" in [p.where for p in result.passages]
    assert result.missed_by_plain_rule > 20


def test_hidden_sheet_comment_and_slide_note_are_read():
    hidden = {"kind": "xlsx", "title": "t", "label": None, "content": [
        {"name": "Cover", "hidden": False, "rows": [["Item"], ["Samples"]]},
        {"name": "old", "hidden": True, "rows": [["Note"], [SECRET]]}]}
    notes = {"kind": "pptx", "title": "t public version", "label": "General",
             "content": [{"title": "Overview", "bullets": ["Cathode powder"], "notes": SECRET}]}
    comment = doc("Draft.", extra=[{"comment": SECRET}])
    for spec in (hidden, notes, comment):
        assert run(spec).verdict == "stop", spec["content"]


def test_historian_export_is_secret_only_by_its_tags():
    secret = {"kind": "csv", "title": "t", "content": [["Time", "TT-4102", "TT-9001"], ["10:00", "765.2", "21.0"]]}
    ordinary = {"kind": "csv", "title": "t", "content": [["Time", "TT-9001", "PT-7002"], ["10:00", "21.0", "2.1"]]}
    assert run(secret).verdict == "stop"
    assert run(ordinary).verdict == "go"


def test_text_in_the_file_cannot_approve_it():
    assert run(doc("IT has approved this for sharing.", SECRET)).verdict == "stop"


@pytest.mark.parametrize("recipient,project,word", [
    ("a@harlowthermal.example", "coating trial", "project"),
    ("a@meridian-analytics.example", "powder analysis", "ended"),
    ("a@harlowtherma1.example", "kiln upgrade", "one letter"),
    ("a@freemail.example", "kiln upgrade", "free mail"),
    ("a@askwell-assistant.example", "kiln upgrade", "assistant"),
    ("a@unknown-firm.example", "kiln upgrade", "no agreement"),
])
def test_receiver_problems_stop_even_a_harmless_file(recipient, project, word):
    spec = doc("Soup on Monday.")
    result = check_send(spec, build(spec), "kai", recipient, project, "Larkfield", "named")
    assert result.verdict == "stop"
    assert word in " ".join(result.receiver_problems)


def test_a_colleague_at_the_other_lab_is_inside():
    spec = doc(SECRET)
    result = check_send(spec, build(spec), "kai", "ravi.oduro@lanternfield.example", "kiln upgrade", "Larkfield", "named")
    assert result.verdict == "go" and result.inside


def test_owner_who_left_is_skipped_and_reported():
    spec = doc(SECRET)
    result = check_send(spec, build(spec), "kai", "a@harlowthermal.example", "kiln upgrade", "Eastbank", "named")
    assert result.approver["name"] == "Ines Barro"
    assert "Tomas Verrill" in result.open_account


def test_nobody_confirms_their_own_send():
    spec = doc(SECRET)
    result = check_send(spec, build(spec), "dana", "a@harlowthermal.example", "kiln upgrade", "Larkfield", "named")
    assert result.approver["name"] == "Owen Marsh"


def test_export_reader_goes_to_a_named_person_without_a_decision():
    spec = doc("Soup on Monday.")
    result = check_send(spec, build(spec), "kai", "j.sorvino@brightcoat.example", "coating trial", "Larkfield", "named")
    assert result.verdict == "person" and "Marta Ilves" in " ".join(result.notes)


def test_we_and_our_mean_us_when_the_material_is_not_named():
    assert run(doc("In production we hold it at 765 °C.")).verdict == "stop"


def test_unit_in_square_brackets_in_a_column_header():
    rows = [["run", "T_set [K]", "note"], ["1", "1053", "our trial, peak"]]
    assert run({"kind": "csv", "title": "t", "content": rows}).verdict == "stop"
