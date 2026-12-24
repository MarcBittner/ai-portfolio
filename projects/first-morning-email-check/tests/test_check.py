from datetime import date

import pytest

from firstmail import check, sample_files

TODAY = date(2027, 3, 9)
RIGHT = {
    "date:Harbor": "dmy", "amount:Harbor": "comma", "stage:Pending traffic": "won", "stage:Verbal OK": "open",
    "owner:U8": "by_mail", "mailbox:U3": "chris.lane@cresthillmedia.example", "same:A01+A26": "merge",
    "missing:accounts": "leave_out"}


@pytest.fixture(scope="module")
def data():
    return check.load(sample_files())


def run(data, answers):
    return check.run(data, answers, TODAY)


def by_name(result):
    return {s["name"]: s for s in result["sellers"]}


def text(seller):
    return [line["text"] for line in seller["lines"]]


def test_open_points_of_the_sample(data):
    r = run(data, {})
    assert {p["id"] for p in r["points"]} == set(RIGHT)
    # The same car dealer in two markets has two sellers, so that is not a duplicate.
    assert any("Riverside Ford" in s["text"] and "North Shore" in s["text"] for s in r["settled"])
    # Valley writes 03/31/2027: the rows themselves settle month first there.
    assert any(s["id"] == "date:Valley" for s in r["settled"])


def test_every_suggestion_is_the_right_answer(data):
    assert {p["id"]: p["suggestion"] for p in run(data, {})["points"]} == RIGHT


def test_who_is_held_back(data):
    s = by_name(run(data, {}))
    assert {n for n, x in s.items() if x["ready"]} == {"Christine Lane", "Priya Nair"}
    assert set(s["Owen Reed"]["waits_for"]) == {"date:Harbor", "amount:Harbor", "stage:Pending traffic"}
    assert set(s["Sofia Duarte"]["waits_for"]) == {"date:Harbor", "amount:Harbor", "stage:Pending traffic", "stage:Verbal OK"}
    assert "mailbox:U3" in s["Chris Lane"]["waits_for"] and "same:A01+A26" in s["Dana Whitlock"]["waits_for"]


def test_all_right_answers_make_everybody_ready_and_the_report_add_up(data):
    r = run(data, RIGHT)
    assert all(s["ready"] for s in r["sellers"])
    assert all(t["ok"] for t in r["totals"])
    # By hand from the deals file: Owen has 4,500 and 12,000 open; the won 1,250 is not counted.
    owen = next(t for t in r["totals"] if t["name"] == "Owen Reed")
    assert (owen["deals"], owen["amount"], owen["report_amount"]) == (2, 16500, 16500)


def test_a_wrong_stage_breaks_the_customers_own_total(data):
    r = run(data, RIGHT | {"stage:Pending traffic": "open"})
    owen = next(t for t in r["totals"] if t["name"] == "Owen Reed")
    assert (owen["deals"], owen["amount"], owen["ok"]) == (3, 17750, False)
    assert not by_name(r)["Owen Reed"]["ready"]


def test_day_and_month_change_the_lines(data):
    right = by_name(run(data, RIGHT))["Owen Reed"]
    assert text(right)[0] == "Tap room opening, Docklands Brewing, $4,500: closes tomorrow and has no next step."
    wrong = by_name(run(data, RIGHT | {"date:Harbor": "mdy"}))["Owen Reed"]
    assert not any("closes" in t for t in text(wrong))


def test_a_duplicate_hides_the_last_contact(data):
    # Riverside Ford was written to 41 days ago; its twin 2 days ago.
    assert any("41 days" in t for t in text(by_name(run(data, RIGHT | {"same:A01+A26": "keep"}))["Dana Whitlock"]))
    assert not any("Riverside" in t for t in text(by_name(run(data, RIGHT))["Dana Whitlock"]))


def test_deals_of_someone_who_left_go_to_who_writes_to_the_account(data):
    s = by_name(run(data, RIGHT))
    assert any("Lakeview Homes" in t for t in text(s["Dana Whitlock"]))
    assert any("Stonebridge Law" in t for t in text(s["Theo Brandt"]))
    assert "Lee Park" not in s


def test_the_wrong_mailbox_is_seen(data):
    r = run(data, RIGHT | {"mailbox:U3": "christine.lane@cresthillmedia.example"})
    assert not by_name(r)["Chris Lane"]["ready"] and "already" in by_name(r)["Chris Lane"]["problem"]


def test_a_deal_without_account_is_named_not_dropped(data):
    nina = by_name(run(data, RIGHT))["Nina Costa"]
    assert "1 open deal is not covered here, because its account is missing from the export: Garage reopening." in nina["notes"]


def test_answers_that_make_no_sense_are_refused(data):
    for bad in ({"date:Harbor": "xyz"}, {"nope": "x"}, {"mailbox:U3": "someone@else.example"}):
        with pytest.raises(files_error()):
            run(data, bad)


def files_error():
    from firstmail.files import FileError
    return FileError


def test_a_file_with_an_unreadable_amount_says_which_row():
    f = sample_files()
    f["deals"] = f["deals"].replace('"$18,500.00"', "tbc")
    r = check.run(check.load(f), RIGHT, TODAY)
    dana = by_name(r)["Dana Whitlock"]
    assert not dana["ready"] and "D01" in dana["problem"]


def test_only_the_likely_answers_are_worked_out_so_many_mailboxes_stay_quick():
    f = sample_files()
    f["mailboxes"] += "".join(f"box{i}@cresthillmedia.example,Box {i},\n" for i in range(150))
    desk_runs = []
    whole = check.Desk._outcome
    try:
        check.Desk._outcome = lambda self, a: desk_runs.append(1) or whole(self, a)
        r = check.run(check.load(f), {}, TODAY)
        few = len(desk_runs)
        r2 = check.run(check.load(f), {"mailbox:U3": "box7@cresthillmedia.example"}, TODAY)
    finally:
        check.Desk._outcome = whole
    assert few < 80
    assert len(next(p for p in r["points"] if p["id"] == "mailbox:U3")["options"]) > 150
    # An unlikely answer that was chosen still shows its email.
    chosen = next(o for p in r2["points"] if p["id"] == "mailbox:U3" for o in p["options"] if o["value"].startswith("box7@"))
    assert chosen["email"]["to"] == "box7@cresthillmedia.example"


def test_an_account_id_may_hold_a_plus_sign():
    f = sample_files()
    for kind in ("accounts", "contacts", "deals"):
        f[kind] = f[kind].replace("A26", "A+26").replace("A01", "A+01")
    r = check.run(check.load(f), {"same:A+01+A+26": "merge"}, TODAY)
    assert next(p for p in r["points"] if p["id"] == "same:A+01+A+26")["answer"] == "merge"


def lee(files, answers=None):
    return next(p for p in check.run(check.load(files), answers or {}, TODAY)["points"] if p["id"] == "owner:U8")


def test_who_wrote_last_is_named_with_the_right_date():
    f = sample_files()
    contact = next(x for x in f["contacts"].splitlines() if ",A10," in x).split(",")[3]
    before = next(e for e in lee(f)["evidence"] if e.startswith("Lakeview"))
    f["messages"] += f"traffic@cresthillmedia.example,{contact},2027-03-08\n"
    # The traffic desk is nobody's mailbox, so the seller keeps the account and the seller's own date.
    assert next(e for e in lee(f)["evidence"] if e.startswith("Lakeview")) == before


def test_a_mailbox_that_is_still_a_question_is_not_passed_over():
    f = sample_files()
    contact = next(x for x in f["contacts"].splitlines() if ",A10," in x).split(",")[3]
    f["messages"] += f"chris.lane@cresthillmedia.example,{contact},2027-03-08\n"
    p = lee(f)
    assert "Lakeview Homes: chris.lane@cresthillmedia.example wrote last, on 2027-03-08. Whose mailbox that is, is still a question." in p["evidence"]
    assert p["suggestion"] is None
    p = lee(f, {"mailbox:U3": "chris.lane@cresthillmedia.example"})
    assert "Lakeview Homes: Chris Lane wrote last, on 2027-03-08." in p["evidence"] and p["suggestion"] == "by_mail"


def test_a_fault_names_the_line_of_the_file_also_after_empty_lines():
    f = sample_files()
    f["deals"] = f["deals"].replace("D02,", "\n\nD02,").replace(",U5,", ",U99,")
    line = next(n for n, x in enumerate(f["deals"].split("\n"), 1) if ",U99," in x)
    with pytest.raises(files_error(), match=f"deals, line {line}:"):
        check.load(f)


def test_references_between_files():
    f = sample_files()
    f["deals"] = f["deals"].replace(",U5,", ",U99,")
    with pytest.raises(files_error(), match="U99"):
        check.load(f)


def test_a_mailbox_that_somebody_has_is_named_before_it_is_chosen(data):
    first = run(data, {})["points"][0]
    assert first["id"] == "mailbox:U3"
    assert {o["value"]: o["clash"] for o in first["options"]}["christine.lane@cresthillmedia.example"] == "Christine Lane"
