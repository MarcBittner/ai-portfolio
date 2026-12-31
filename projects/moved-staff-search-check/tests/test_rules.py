import json

import pytest

from companysearch import acl, check, company

C = company.load()


def closed_titles(run):
    return sorted(f["title"] for f in run["seen_closed"])


def titles_of(team):
    return sorted(d["title"] for d in C.documents.values() if d["team"] == team)


def test_the_made_up_company_has_the_stated_size():
    assert (len(C.documents), len(C.people), len(C.questions)) == (40, 5, 30)


def test_readers_take_the_acl_info_shape():
    index = acl.first_index(C)
    line = acl.document_line(C, "annual-budget-2027", index["annual-budget-2027"])
    assert line["acl_info"] == {
        "readers": [{"principals": [{"user_id": "ana@example.com"}, {"user_id": "carla@example.com"}]}]
    }
    company_wide = acl.document_line(C, "travel-policy", index["travel-policy"])
    assert company_wide["acl_info"]["readers"] == [{"principals": [{"group_id": "all-staff@example.com"}]}]


def test_before_any_change_every_question_goes_right_and_nothing_closed_shows():
    run = check.report(C, "move", updated=False)["before"]
    assert (run["right"], run["total"], run["seen_closed"]) == (30, 30, [])


def test_after_the_move_the_old_copy_still_shows_every_finance_file():
    run = check.report(C, "move", updated=False)["stale"]
    assert closed_titles(run) == titles_of("finance")
    # only the company-wide questions still go right: Finance leaks, Sales is missing
    assert run["right"] == 6


def test_bringing_the_readers_up_to_date_closes_finance_and_opens_sales():
    report = check.report(C, "move", updated=True)
    run = report["current"]
    assert run["seen_closed"] == []
    assert run["right"] == 30
    sales = [r for r in run["rows"] if r["about"] == "sales"]
    assert len(sales) == 12 and all(r["right"] and r["file"] for r in sales)
    assert len(report["import_lines"]) == 24


def test_a_file_whose_sharing_was_taken_back_stays_visible_until_imported_again():
    stale = check.report(C, "unshare", updated=False)["stale"]
    assert closed_titles(stale) == ["Finance pay review notes"]
    assert stale["right"] == 29
    fixed = check.report(C, "unshare", updated=True)
    assert fixed["current"]["seen_closed"] == [] and fixed["current"]["right"] == 30
    assert [json.loads(x)["id"] for x in fixed["import_lines"]] == ["pay-review-notes"]


def test_an_import_that_leaves_one_file_out_leaves_that_file_open():
    truth = C.truth("move")
    lines = acl.import_lines(C, C.truth(None), truth)
    index = acl.import_documents(acl.first_index(C), [x for x in lines if '"loan-terms"' not in x])
    run = check.ask_all(C, index, truth, "ana")
    assert closed_titles(run) == ["Bank loan terms"]


def test_incremental_import_keeps_the_documents_it_does_not_name():
    index = acl.first_index(C)
    after = acl.import_documents(index, acl.import_lines(C, C.truth(None), C.truth("unshare")))
    assert set(after) == set(index)
    assert after["travel-policy"] == index["travel-policy"]
    assert index["pay-review-notes"] != after["pay-review-notes"], "the first copy is not edited in place"


def test_a_search_never_returns_a_file_the_copy_does_not_let_the_person_read():
    index = acl.first_index(C)
    for question in C.questions:
        for person in C.people:
            for hit in check.search.find(C, index, person, question["question"]):
                assert acl.may_read(index[hit], person)


def test_an_unknown_change_is_refused():
    with pytest.raises(KeyError):
        check.report(C, "nonsense", updated=False)
