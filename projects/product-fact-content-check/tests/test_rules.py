import builtins
import io
import json
from pathlib import Path

from factcheck import release
from factcheck.checks import check_text
from factcheck.color import ciede2000, lab_of_hex
from factcheck.pictures import file_label

DATA = Path(release.__file__).parent / "data"


def verdicts(sheet):
    return {p: r["verdict"] for p, r in release.run(sheet).items()}


def test_two_tan_looking_pictures_get_different_answers():
    # oat under a warm lamp and tan in daylight have nearly the same color in the file
    oat_lamp, tan_day = release.measure("pic14"), release.measure("pic15")
    assert ciede2000(lab_of_hex(oat_lamp["fabric_in_file"]), lab_of_hex(tan_day["fabric_in_file"]), kl=2) < 8
    assert verdicts("today")["pic14"] == "go"
    assert verdicts("today")["pic15"] == "held"


def test_black_legs_are_held_today_and_can_go_when_the_legs_change():
    assert verdicts("today")["pic16"] == "held"
    assert verdicts("black_legs")["pic16"] == "go"


def test_the_contact_sheet():
    today, black = verdicts("today"), verdicts("black_legs")
    sheet = [p["id"] for p in release.PIECES.values() if p["sheet"]]
    assert len(sheet) == 12
    assert sum(today[p] == "go" for p in sheet) == 7
    assert sum(black[p] == "go" for p in sheet) == 3


def test_an_approval_falls_only_where_a_shown_fact_changed():
    today, black, weave = (release.run(s) for s in ("today", "black_legs", "stain_weave"))
    # the fabric close-up shows no leg
    assert today["pic17"]["key"] == black["pic17"]["key"] == weave["pic17"]["key"]
    # a picture with legs loses it when the legs change, not when only care and stain test change
    assert today["pic13"]["key"] != black["pic13"]["key"]
    assert today["pic13"]["key"] == weave["pic13"]["key"]
    assert today["txt15"]["key"] != weave["txt15"]["key"]
    assert today["txt15"]["key"] == black["txt15"]["key"]


def claims(*pairs):
    return [{"fact": f, "words": w} for f, w in pairs]


def test_a_claim_word_no_reading_covers_goes_to_a_person():
    sheet = release.SHEETS["today"]
    text = "A three-seat sofa, machine washable."
    covered = claims(("seats", "three-seat"), ("care", "machine washable"))
    assert check_text(text, covered, sheet)["verdict"] == "held"
    result = check_text(text, covered[:1], sheet)
    assert result["verdict"] == "person"
    assert "washable" in result["reasons"][0]["text"]


def test_words_the_text_does_not_hold_go_to_a_person():
    result = check_text("A sofa.", claims(("seats", "three-seat")), release.SHEETS["today"])
    assert result["verdict"] == "person"


def test_walnut_as_a_finish_is_right_and_walnut_as_wood_is_not():
    sheet = release.SHEETS["today"]
    right = check_text("Walnut-finish legs.", claims(("leg_material", "Walnut-finish legs")), sheet)
    wrong = check_text("Solid walnut legs.", claims(("leg_material", "Solid walnut legs")), sheet)
    assert (right["verdict"], wrong["verdict"]) == ("go", "held")


def test_a_file_whose_label_was_cut_out_is_held():
    data = (DATA / "pictures" / "pic13.jpg").read_bytes()
    assert file_label(data) == "algorithmicMedia"
    size = int.from_bytes(data[4:6], "big")
    assert data[2:4] == b"\xff\xe1"
    cut = data[:2] + data[4 + size:]
    assert file_label(cut) is None
    result = release.check_piece(release.PIECES["pic13"], release.SHEETS["today"], data=cut)
    assert result["verdict"] == "held"
    assert any(r["kind"] == "label" for r in result["reasons"])


def test_the_checker_never_opens_the_answer_key(monkeypatch):
    opened = []

    def spy(real):
        def wrapper(file, *a, **k):
            opened.append(str(file))
            return real(file, *a, **k)
        return wrapper

    monkeypatch.setattr(builtins, "open", spy(builtins.open))
    monkeypatch.setattr(io, "open", spy(io.open))
    release.measure.cache_clear()
    for sheet in release.SHEETS:
        release.run(sheet)
    assert any("pic13" in name for name in opened), "the spy sees picture reads"
    assert not [n for n in opened if "answer_key" in n or "judged" in n or "tools" in n]


def test_the_numbers_on_the_page_equal_a_fresh_run():
    judged = json.loads((DATA / "judged_by_hand.json").read_text())
    for sheet in release.SHEETS:
        release.measure.cache_clear()
        fresh = release.run(sheet)
        shown = release.scores(sheet)
        for kind in ("picture", "text"):
            ids = [p["id"] for p in release.PIECES.values() if p["set"] == "measured" and p["kind"] == kind]
            assert len(ids) == 12
            let = sum(fresh[i]["verdict"] == "go" and judged[i][sheet] == "held" for i in ids)
            held = sum(fresh[i]["verdict"] == "held" and judged[i][sheet] == "go" for i in ids)
            person = sum(fresh[i]["verdict"] == "person" for i in ids)
            row = shown[kind]
            assert (row["wrong_let_through"], row["right_held"], row["to_a_person"]) == (let, held, person)
