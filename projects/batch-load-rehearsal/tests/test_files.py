"""Questions about the files, and files a visitor brings."""

from loadrehearsal import sample
from tests.test_rehearsal import DECIDED, answers, run


def test_open_questions_block_the_load():
    report = run(decisions={})
    assert {f["id"] for f in report["findings"]} == set(DECIDED)
    assert not report["can_load"]
    for missing in DECIDED:
        partial = {k: v for k, v in DECIDED.items() if k != missing}
        assert not run(decisions=partial)["can_load"]


def test_decision_that_was_never_offered_counts_as_open():
    report = run(decisions=DECIDED | {"unmatched:complaints:C-91": "EB-26-0308"})
    assert not report["can_load"]


def test_transposed_batch_number_gets_candidates_with_evidence():
    f = next(f for f in run(decisions={})["findings"] if f["id"] == "unmatched:complaints:C-91")
    assert [o["value"] for o in f["options"]] == ["EB-26-0317", "EB-26-0311", "none"]
    assert "same product" in f["options"][0]["why"] and "two digits swapped" in f["options"][0]["why"]
    assert "other product" in f["options"][1]["why"]


def with_file(name, text, feed="lab"):
    return [f for f in sample.tonight() if f["name"] != name] + [{"name": name, "feed": feed, "text": text}]


def test_same_version_with_two_contents_is_a_question():
    text = (
        "sample_id,revision,batch_no,test,result,unit,limit_max,reported_at\n"
        "L-317-P,1,EB-26-0317,Particles,81,per mL,50,2026-06-04T09:20:00Z\n"
    )
    report = run(files=with_file("lab_mine.csv", text))
    f = next(f for f in report["findings"] if f["kind"] == "conflict")
    assert "L-317-P" in f["title"] and not report["can_load"]
    held = run(files=with_file("lab_mine.csv", text), decisions=DECIDED | {f["id"]: "hold"})
    assert held["can_load"] and answers(held)["EB-26-0317"] == "Shipped, lab test failed"


def test_unreadable_rows_and_new_columns_are_questions():
    text = (
        "sample_id,revision,batch_no,test,result,unit,limit_max,reported_at,patient_email\n"
        "L-324-E,1,EB-26-0324,Endotoxin,abc,EU/mL,0.5,2026-06-12T09:20:00Z,a@example.org\n"
        "L-324-P,1,EB-26-0324,Particles,12,per L,50,2026-06-12T09:20:00Z,b@example.org\n"
        ",1,EB-26-0324,Particles,12,per mL,50,2026-06-12T09:20:00Z,c@example.org\n"
    )
    report = run(files=with_file("mine.csv", text))
    kinds = {f["kind"]: f for f in report["findings"]}
    assert {"rows", "new_column"} <= set(kinds)
    assert len(kinds["rows"]["evidence"]) == 3
    assert "a@example.org" not in str(report)


def test_missing_feed_and_garbage_file():
    only = [{"name": "x.txt", "feed": "planning", "text": "\x00\x01 hello, this is not a table"}]
    report = run(files=only)
    assert not report["can_load"]
    assert {f["id"] for f in report["findings"] if f["kind"] == "empty"} == {
        "empty:planning",
        "empty:filling",
        "empty:lab",
        "empty:coldstore",
        "empty:complaints",
    }


def test_reordering_and_repeating_files_never_changes_the_good_rule():
    base = answers(run())
    files = sample.tonight()
    for shift in range(len(files)):
        moved = files[shift:] + files[:shift] + files[:2]
        report = run(files=[f | {"name": f"{i}_{f['name']}"} for i, f in enumerate(moved)])
        assert report["can_load"], report["findings"]
        assert answers(report) == base


def test_button_labels_name_the_choice():
    labels = {o["label"] for f in run(decisions={})["findings"] for o in f["options"]}
    assert labels == {
        "Read good_units as units_good",
        "Hold this file back",
        "Load without it and show the gap",
        "It is EB-26-0317",
        "It is EB-26-0311",
        "Load it without a batch",
    }
