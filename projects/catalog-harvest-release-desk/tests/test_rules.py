"""Cases worked out by hand: a small live catalog, one harvest, and what may happen to each dataset."""

import copy

import pytest

from harvestdesk.rules import Policy, Record, evidence, make_plan, plain_sync, similarity, validate


def body(key, title="Sea ice extent", doi=None, access="public", modified="2031-05-01", file=None, **extra):
    b = {
        "identifier": key,
        "title": title,
        "description": f"{title}, described.",
        "keyword": ["ice"],
        "modified": modified,
        "publisher": {"name": "Polar office"},
        "contactPoint": {"fn": "Data desk", "hasEmail": "mailto:data@example.org"},
        "accessLevel": access,
        "bureauCode": ["900:00"],
        "programCode": ["900:001"],
        "temporal": "2020-01-01/2030-12-31",
        "spatial": "Arctic",
        "distribution": [
            {"downloadURL": f"https://files.example.org/{file or key + '.csv'}", "mediaType": "text/csv"}
        ],
    }
    if doi:
        b["landingPage"] = f"https://doi.org/{doi}"
    if access != "public":
        b["rights"] = "Under review."
    return b | extra


def live(cid, b, **kw):
    return Record(cid, b["identifier"], copy.deepcopy(b), **kw)


def run(records, incoming, declared=None, **kw):
    declared = len(incoming) if declared is None else declared
    ev = evidence(incoming, declared, kw.get("withdrawn", ()))
    return make_plan(records, incoming, ev, **kw)


def by_id(plan):
    return {i["catalog_id"]: i for i in plan["items"] if i["catalog_id"]}


TEN = [body(f"d{n}", f"Series {n}", doi=f"10.5555/d{n}") for n in range(10)]
LIVE = [live(f"c{n}", b) for n, b in enumerate(TEN)]


# --- absence is evidence only after a complete read ---

def test_a_short_read_removes_nothing_but_still_carries_updates():
    changed = TEN[0] | {"title": "Series 0, corrected", "modified": "2031-05-02"}
    incoming = [changed] + TEN[1:6]
    plan = run(LIVE, incoming, declared=10, misses={"d9": 5})
    assert plan["counts"] == {"update": 1, "same": 5, "unread": 4}
    plain = plain_sync(LIVE, incoming)
    assert (plain["removed"], plain["updated"], plain["added"]) == (4, 1, 0)


def test_the_same_row_twice_does_not_stand_in_for_the_one_that_was_skipped():
    incoming = TEN[:9] + [TEN[0]]
    ev = evidence(incoming, 10)
    assert (ev.received, ev.complete) == (9, False)
    assert by_id(run(LIVE, incoming, declared=10))["c9"]["action"] == "unread"


def test_no_declared_total_proves_nothing():
    ev = evidence(TEN[:9], None)
    assert not ev.complete
    assert by_id(make_plan(LIVE, TEN[:9], ev, misses={"d9": 3}))["c9"]["action"] == "unread"


def test_missing_waits_for_the_set_number_of_nights():
    assert by_id(run(LIVE, TEN[:9], misses={"d9": 1}))["c9"]["action"] == "missing"
    assert by_id(run(LIVE, TEN[:9], misses={"d9": 2}))["c9"]["action"] == "retire"
    three = Policy(nights=3)
    assert by_id(run(LIVE, TEN[:9], misses={"d9": 2}, policy=three))["c9"]["action"] == "missing"


def test_a_stated_withdrawal_counts_at_once_even_in_a_short_read():
    plan = run(LIVE, TEN[:5], declared=10, withdrawn={"d9"})
    assert by_id(plan)["c9"]["action"] == "retire"
    assert plan["counts"]["unread"] == 4


def test_too_many_removals_become_one_question():
    misses = {"d8": 2, "d9": 2}
    plan = run(LIVE, TEN[:8], misses=misses)  # 2 of 10 is over the 10% limit
    assert plan["counts"]["ask"] == 2 and "retire" not in plan["counts"]
    [q] = plan["questions"]
    assert q["kind"] == "mass"
    assert run(LIVE, TEN[:8], misses=misses, decisions={q["id"]: "allow"})["counts"]["retire"] == 2
    assert run(LIVE, TEN[:8], misses=misses, decisions={q["id"]: "keep"})["counts"]["kept"] == 2
    assert run(LIVE, TEN[:8], misses=misses, policy=Policy(limit_percent=20))["counts"]["retire"] == 2


# --- a new identifier is not a new dataset ---

def test_same_doi_under_a_new_identifier_keeps_the_page():
    renamed = TEN[3] | {"identifier": "new-3"}
    item = by_id(run(LIVE, TEN[:3] + TEN[4:] + [renamed]))["c3"]
    assert (item["action"], item["key"], item["new_key"]) == ("rekey", "d3", "new-3")


def test_a_different_doi_is_a_different_dataset_however_alike_the_rest():
    a, b = body("a", doi="10.5555/v1", file="x.csv"), body("b", doi="10.5555/v2", file="x.csv")
    assert similarity(a, b)[0] == 0
    plan = run([live("c", a)], [b], misses={"a": 1})
    assert plan["counts"] == {"missing": 1, "add": 1}


def test_without_a_doi_title_file_period_and_area_must_agree():
    old = body("a", "Dust storm atlas", file="atlas.csv")
    assert similarity(old, body("b", "Dust storm atlas", file="atlas.csv"))[0] == 100
    assert similarity(old, body("b", "Dust storm atlas", file="other.csv"))[0] == 75
    plan = run([live("c", old)], [body("b", "Dust storm atlas", file="atlas.csv")])
    assert plan["counts"] == {"rekey": 1}
    assert run([live("c", old)], [body("b", "Dust storm atlas", file="other.csv")])["counts"] == {"ask": 1}


def test_a_different_level_or_revision_number_is_never_matched_without_a_person():
    old = body("a", "Dust opacity maps Level 2", file="m.csv")
    score, _ = similarity(old, body("b", "Dust opacity maps Level 3", file="m.csv"))
    assert score == 79  # 37 + 25 + 10 + 10 = 82 on the other signs, so it is capped
    assert run([live("c", old)], [body("b", "Dust opacity maps Level 3", file="m.csv")])["counts"] == {"ask": 1}


def test_an_ambiguous_match_is_asked_and_each_answer_has_its_consequence():
    old = body("a", "Crater rim profiles", file="rim.csv")
    r2, r3 = body("b", "Crater rim profiles revision 2", file="rim.csv"), body("c", "Crater rim profiles revision 3")
    args = ([live("c1", old)], [r2, r3])
    plan = run(*args)
    [q] = plan["questions"]
    assert q["kind"] == "match" and [o["value"] for o in q["options"]] == ["same:b", "same:c", "none"]
    assert plan["counts"] == {"ask": 1}  # neither candidate slips out as a new dataset
    yes = run(*args, decisions={q["id"]: "same:b"})
    assert yes["counts"] == {"rekey": 1, "add": 1}
    assert by_id(yes)["c1"]["new_key"] == "b"
    assert run(*args, decisions={q["id"]: "none"}, misses={"a": 1})["counts"] == {"missing": 1, "add": 2}


def test_an_answer_does_not_survive_a_change_in_what_was_asked():
    old, r2 = body("a", "Crater rim profiles"), body("b", "Crater rim profiles revision 2")
    [q] = run([live("c1", old)], [r2])["questions"]
    changed = r2 | {"description": "Now covers another crater."}
    assert run([live("c1", old)], [changed], decisions={q["id"]: "same:b"})["counts"] == {"ask": 1}


def test_in_a_short_read_a_lookalike_waits_instead_of_becoming_a_second_page():
    old = body("a", "Crater rim profiles", file="rim.csv")
    plan = run([live("c1", old)], [body("b", "Crater rim profiles", file="rim.csv")], declared=9)
    assert plan["counts"] == {"unread": 1, "wait": 1}


def test_going_back_to_an_earlier_identifier_finds_the_same_page():
    rec = live("c1", body("new", "Tide tables"), aliases=["old"])
    item = by_id(run([rec], [body("old", "Tide tables")]))["c1"]
    assert (item["action"], item["new_key"]) == ("rekey", "old")


# --- access: closing never waits, opening always does ---

def test_restricting_applies_even_when_the_rest_of_the_record_is_broken_or_old():
    broken = TEN[2] | {"accessLevel": " Non-Public", "contactPoint": {}, "modified": "2001-01-01"}
    plan = run(LIVE, [broken], declared=10)
    assert by_id(plan)["c2"]["action"] == "takedown"
    assert by_id(plan)["c2"]["access"] == "non-public"


def test_opening_needs_a_person():
    rec = live("c", body("a", access="non-public"))
    plan = run([rec], [body("a")])
    [q] = plan["questions"]
    assert q["kind"] == "access" and q["needs_note"]
    assert run([rec], [body("a")], decisions={q["id"]: "allow"})["counts"] == {"update": 1}
    assert run([rec], [body("a")], decisions={q["id"]: "keep"})["counts"] == {"kept": 1}


def test_a_restricted_dataset_cannot_become_public_by_changing_its_identifier():
    rec = live("c", body("a", access="non-public", doi="10.5555/x"))
    incoming = [body("b", doi="10.5555/x")]
    assert run([rec], incoming)["questions"][0]["kind"] == "access"
    assert plain_sync([rec], incoming)["opened"] == 1


def test_a_retired_restricted_dataset_does_not_come_back_public():
    rec = live("c", body("a", access="non-public"), state="retired")
    assert run([rec], [body("a")])["questions"][0]["kind"] == "access"
    back = run([live("c", body("a"), state="retired")], [body("a")])
    assert by_id(back)["c"]["action"] == "add"


# --- a bad row never replaces a good one ---

def test_invalid_older_and_doubled_rows_leave_the_live_version_alone():
    incoming = copy.deepcopy(TEN)
    del incoming[0]["contactPoint"]["hasEmail"]
    incoming[1]["modified"] = "2031-04-30"
    incoming.append(incoming[2] | {"title": "Another title"})
    got = by_id(run(LIVE, incoming, declared=10))
    assert [got[c]["action"] for c in ("c0", "c1", "c2", "c3")] == ["reject", "older", "reject", "same"]


def test_a_dataset_already_listed_from_another_source_is_not_listed_twice():
    plan = run(LIVE, TEN + [body("z", doi="10.5555/OTHER")], others={"10.5555/other": "Earth API"})
    assert plan["counts"] == {"same": 10, "duplicate": 1}
    twin = run(LIVE, TEN + [TEN[0] | {"identifier": "z"}])
    assert twin["counts"] == {"same": 10, "duplicate": 1}


@pytest.mark.parametrize("change, field", [
    ({"title": " "}, "title"),
    ({"keyword": []}, "keyword"),
    ({"modified": "14/05/2031"}, "modified"),
    ({"modified": "2031-02-30"}, "modified"),
    ({"accessLevel": "open"}, "accessLevel"),
    ({"accessLevel": "restricted public"}, "rights"),
    ({"bureauCode": ["9:0"]}, "bureauCode"),
    ({"distribution": [{"downloadURL": "https://x.example.org/a"}]}, "distribution"),
    ({"distribution": "a file"}, "distribution"),
    ({"publisher": 7}, "publisher"),
])
def test_validation_names_the_field(change, field):
    assert validate(body("a")) == []
    assert [p["field"] for p in validate(body("a") | change)] == [field]


def test_rows_that_are_not_records_are_reported_not_fatal():
    plan = run(LIVE, TEN + [None, 3, {"title": "no id"}, {"identifier": ["x"]}], declared=10)
    assert plan["counts"] == {"same": 10, "reject": 4}


def test_the_fingerprint_moves_with_rules_answers_and_content():
    a = run(LIVE, TEN[:9], misses={"d9": 1})["fingerprint"]
    assert a == run(LIVE, TEN[:9], misses={"d9": 1})["fingerprint"]
    assert a != run(LIVE, TEN[:9], misses={"d9": 1}, policy=Policy(nights=1))["fingerprint"]


def test_when_two_copies_disagree_the_strictest_access_counts():
    incoming = TEN + [TEN[4] | {"accessLevel": "non-public"}]
    item = by_id(run(LIVE, incoming, declared=10))["c4"]
    assert (item["action"], item["access"]) == ("takedown", "non-public")


def test_two_old_records_cannot_both_become_the_same_new_one():
    olds = [live("c1", body("a", "Crater rim profiles")), live("c2", body("b", "Crater rim profiles"))]
    new = [body("n", "Crater rim profiles revision 2")]
    first, second = run(olds, new)["questions"]
    plan = run(olds, new, decisions={first["id"]: "same:n", second["id"]: "same:n"})
    assert plan["counts"] == {"rekey": 1, "ask": 1}
    done = run(olds, new, decisions={first["id"]: "same:n", second["id"]: "none"})
    assert done["counts"] == {"rekey": 1, "missing": 1}


def test_many_lookalikes_show_the_closest_and_release_none_of_them():
    old = body("a", "Crater rim profiles")
    plan = run([live("c1", old)], [body(f"n{i}", f"Crater rim profiles revision {i}") for i in range(9)])
    [q] = plan["questions"]
    assert plan["counts"] == {"ask": 1} and len(q["options"]) == 6 and "5 closest of 9" in q["text"]


def test_a_near_tie_is_not_decided_by_the_desk():
    old = body("a", "Dust storm atlas", file="atlas.csv")
    twins = [body("b", "Dust storm atlas", file="atlas.csv"), body("c", "Dust storm atlas", file="atlas.csv")]
    assert run([live("c1", old)], twins)["counts"] == {"ask": 1}


@pytest.mark.parametrize("older", ["2020", "2030-12", "2031-04"])
def test_an_older_copy_dated_only_by_year_or_month_does_not_replace_the_live_one(older):
    incoming = TEN[1:] + [TEN[0] | {"title": "Series 0, old draft", "modified": older}]
    assert by_id(run(LIVE, incoming))["c0"]["action"] == "older"


def test_a_coarser_date_that_covers_the_live_one_is_not_older():
    incoming = TEN[1:] + [TEN[0] | {"title": "Series 0, corrected", "modified": "2031"}]
    assert by_id(run(LIVE, incoming))["c0"]["action"] == "update"


def test_two_rows_under_an_earlier_identifier_do_not_count_the_dataset_as_missing():
    records = [live("c0", TEN[0], aliases=["old-0"]), *LIVE[1:]]
    twice = [TEN[0] | {"identifier": "old-0"}, TEN[0] | {"identifier": "old-0", "title": "Other"}]
    plan = run(records, TEN[1:] + twice, misses={"d0": 2})
    assert plan["counts"] == {"reject": 1, "same": 9}


def test_two_copies_under_an_earlier_identifier_still_close_access():
    records = [live("c0", TEN[0], aliases=["old-0"]), *LIVE[1:]]
    twice = [TEN[0] | {"identifier": "old-0"},
             TEN[0] | {"identifier": "old-0", "accessLevel": "non-public", "rights": "Held."}]
    assert by_id(run(records, TEN[1:] + twice))["c0"]["action"] == "takedown"
