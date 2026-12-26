"""Small cases whose answer can be read off the page."""
import pytest

from editrescue.keys import key_of
from editrescue.plan import make_plan
from editrescue.tables import Refused

HEAD = "build,line_key,company,po,line,part,due,changed_at\n"
E = "edit_id,edited_at,edited_by,key,property,value\n"


def build(day, rows):
    return "".join(f"2026-03-{day:02d}T02:00,{r}\n" for r in rows)


# The key is a row number. On the 3rd a line is inserted above, on the 4th the branch brings a second company with the same order 700.
# The gear box line repeats a part inside one company, so the part cannot be the key.
D2 = ["1,A,700,10,pump seal,2026-04-01,2026-02-20T08:00", "2,A,700,20,drive shaft,2026-04-02,2026-02-20T08:00",
      "3,A,800,10,gear box,2026-04-03,2026-02-20T08:00"]
D3 = ["1,A,650,10,gear box,2026-04-09,2026-03-02T09:00", "2,A,700,10,pump seal,2026-04-01,2026-02-20T08:00",
      "3,A,700,20,drive shaft,2026-04-02,2026-02-20T08:00", "4,A,800,10,gear box,2026-04-03,2026-02-20T08:00"]
D4 = ["1,A,650,10,gear box,2026-04-09,2026-03-02T09:00", "2,A,700,10,pump seal,2026-04-01,2026-02-20T08:00",
      "3,A,700,20,drive shaft,2026-04-22,2026-03-03T16:00", "4,B,700,10,pump seal,2026-05-01,2026-03-01T08:00",
      "5,A,800,10,gear box,2026-04-03,2026-03-03T17:00"]
BUILDS = HEAD + build(2, D2) + build(3, D3) + build(4, D4)


def plan(edits, columns=("company", "po", "line"), wins=None, builds=BUILDS, late=""):
    return make_plan(builds, E + "\n".join(edits), late, "line_key", list(columns) if columns else None, wins or {})


def edit(p, eid):
    return next(e for e in p["edits"] if e["edit_id"] == eid)


def test_the_key_that_names_a_line_is_found_and_the_row_number_is_refused():
    p = plan(["e1,2026-03-02T10:00,p,3,note,x"], None)
    assert p["search"]["best"]["columns"] == ["company", "po", "line"]
    assert not p["search"]["old"]["ok"] and "another object" in p["search"]["old"]["why"]


def test_an_edit_belongs_to_the_line_its_key_meant_on_that_day():
    # On the 2nd key 3 was the gear box. On the 3rd it is the drive shaft. Two people wrote on key 3.
    p = plan(["e1,2026-03-02T10:00,p,3,note,gear", "e2,2026-03-03T10:00,p,3,note,shaft"], None)
    a, b = edit(p, "e1"), edit(p, "e2")
    assert (a["made_on"]["label"], a["today"], a["today_on"]["label"]) == ("gear box", "wrong", "drive shaft")
    assert (b["made_on"]["label"], b["today"], b["merge"]) == ("drive shaft", "right", "right")
    assert p["verdict"] == "stop"
    # Neither replaces the other: they are two lines.
    p = plan(["e1,2026-03-02T10:00,p,3,note,gear", "e2,2026-03-03T10:00,p,3,note,shaft"], wins={})
    assert {(a["key"], a["value"]) for a in p["apply"]} == {("A|800|10", "gear"), ("A|700|20", "shaft")}
    assert p["verdict"] == "ready"


def test_the_merge_moves_an_edit_that_was_right_until_today():
    e = edit(plan(["e1,2026-03-03T10:00,p,4,note,x"], None), "e1")
    assert (e["today"], e["merge"], e["merge_on"]["label"]) == ("right", "wrong", "pump seal")


def test_order_and_line_alone_collide_with_the_second_company():
    p = plan(["e1,2026-03-03T10:00,p,4,note,x"], ("po", "line"))
    assert p["verdict"] == "stop" and "700 / 10" in p["tried_key"]["why"] and not p["apply"]


def test_who_wins():
    # e1: the source moved the date of the shaft to 22 April after the edit. e2: it only touched another column of the gear box.
    edits = ["e1,2026-03-03T10:00,p,3,due,2026-04-10", "e2,2026-03-03T10:00,p,4,due,2026-04-12"]
    fates = lambda w: [edit(plan(edits, wins={"due": w} if w else {}), i)["fate"] for i in ("e1", "e2")]
    assert fates("") == ["undecided", "undecided"]
    assert fates("edit") == ["move", "move"]
    assert fates("row") == ["source", "dropped"]
    assert fates("column") == ["source", "move"]
    prop = plan(edits)["properties"][0]
    assert (prop["newer"], prop["row_drops"], prop["row_drops_wrongly"], prop["suggested"]) == (1, 2, 1, "")


def test_source_that_took_over_the_value():
    p = plan(["e1,2026-03-03T10:00,p,3,due,2026-04-22"], wins={"due": "column"})
    assert edit(p, "e1")["fate"] == "caught_up" and p["properties"][0]["suggested"] == "column" and not p["apply"]


def test_later_edit_replaces_the_earlier_one_even_across_two_keys():
    # The gear box was key 3 on the 2nd and key 4 on the 3rd.
    p = plan(["e1,2026-03-02T10:00,p,3,note,first", "e2,2026-03-03T10:00,p,4,note,second"])
    assert edit(p, "e1")["fate"] == "replaced" and [a["value"] for a in p["apply"]] == ["second"]


def test_edits_after_the_export_change_the_plan():
    p = plan(["e1,2026-03-03T10:00,p,4,note,first"], late=E + "e9,2026-03-03T18:00,p,4,note,later")
    assert [a["value"] for a in p["apply"]] == ["later"] and p["late"] == 1


def test_line_gone_and_edit_without_a_build():
    gone = BUILDS.replace("2026-03-04T02:00,5,A,800,10,gear box,2026-04-03,2026-03-03T17:00\n", "")
    p = plan(["e1,2026-03-03T10:00,p,4,note,x", "e2,2026-03-01T10:00,p,1,note,x", "e3,2026-03-02T10:00,p,9,note,x"], builds=gone)
    assert [edit(p, i)["fate"] for i in ("e1", "e2", "e3")] == ["gone", "unplaced", "unplaced"]
    assert sum(p["totals"]["fates"].values()) == p["totals"]["edits"] == 3


def test_leading_zeros_do_not_make_a_new_line():
    zeros = BUILDS.replace(",700,10,", ",0700,0010,", 1)
    assert plan(["e1,2026-03-02T10:00,p,1,note,x"], builds=zeros)["apply"][0]["key"] == "A|700|10"


def test_a_bar_inside_a_value_cannot_forge_a_key():
    assert key_of({"a": "x|y", "b": "z"}, ("a", "b")) != key_of({"a": "x", "b": "y|z"}, ("a", "b"))


def test_a_key_that_holds_is_not_blamed_when_the_other_columns_change():
    # The key is a stable record number. Name and date are the only other key, and the date of one object moves.
    b = ("build,k,part,due,site,bin\n2026-03-01,r1,pump,1 Apr,north,a\n2026-03-01,r2,pump,2 Apr,south,b\n2026-03-01,r3,shaft,3 Apr,east,c\n"
         "2026-03-02,r1,pump,9 Apr,north,a\n2026-03-02,r2,pump,2 Apr,south,b\n2026-03-02,r3,shaft,3 Apr,east,d\n")
    for text in (b, b.replace("south", "north").replace(",a\n", ",z\n").replace(",b\n", ",z\n")):
        p = make_plan(text, E + "e1,2026-03-01T10:00,p,r1,note,x", "", "k", None, {})
        assert (p["verdict"], p["search"]["old"]["ok"], edit(p, "e1")["merge"]) == ("fine", True, "right")


def test_a_row_number_is_not_trusted_when_only_the_last_rows_move():
    rows = lambda names: "".join(f"{i},{n},{n}x,{n}y\n" for i, n in enumerate(names))
    day = lambda d, names: "".join(f"2026-03-0{d},{r}\n" for r in rows(names).splitlines())
    text = "build,k,a,b,c\n" + day(1, "pqrstuvw") + day(2, "pqrstuvnw")
    p = make_plan(text, E + "e1,2026-03-01T10:00,p,7,note,x", "", "k", None, {})
    assert p["verdict"] == "stop" and edit(p, "e1")["merge"] == "wrong"


def test_a_property_without_a_live_edit_asks_for_no_choice():
    gone = BUILDS.replace("2026-03-04T02:00,5,A,800,10,gear box,2026-04-03,2026-03-03T17:00\n", "")
    p = plan(["e1,2026-03-03T10:00,p,4,due,2026-04-12", "e2,2026-03-03T10:00,p,2,note,x"], builds=gone)
    assert p["verdict"] == "ready" and [x["name"] for x in p["properties"]] == ["note"]


def test_new_keys_that_repeat_an_old_edited_key_are_counted():
    b = "build,k,no,part\n2026-03-01,1,5,pump\n2026-03-01,2,1,shaft\n2026-03-02,1,9,seal\n2026-03-02,2,5,pump\n2026-03-02,3,1,shaft\n"
    p = make_plan(b, E + "e1,2026-03-01T10:00,p,1,note,x", "", "k", ["no"], {})
    assert p["verdict"] == "ready" and p["reused"] == 1
    assert plan(["e1,2026-03-03T10:00,p,4,note,x"])["reused"] == 0


def test_no_key_at_all():
    b = "build,k,colour\n2026-03-01,1,red\n2026-03-01,2,red\n2026-03-02,1,red\n2026-03-02,2,red\n"
    assert make_plan(b, E + "e,2026-03-01T10:00,p,1,note,x", "", "k", None, {})["verdict"] == "nokey"


@pytest.mark.parametrize("builds,edits,word", [
    ("", "", "empty"), ("a,b\n1,2", "", "first column"), (HEAD + build(2, D2), "", "two"), (HEAD + "yesterday,1,A,7,1,x,,\n", "", "time"),
    (HEAD + build(2, D2 + D2) + build(3, D3), "", "twice"), (BUILDS, E, "none"), (BUILDS, "a\nb", "missing"),
    (BUILDS, E + "e,soon,p,1,note,x", "time"), (BUILDS, E + "e,2026-03-02,p,1,note,x\ne,2026-03-02,p,1,note,x", "twice")])
def test_refusals_name_the_fault(builds, edits, word):
    with pytest.raises(Refused, match=word):
        make_plan(builds, edits, "", "line_key", None, {})
