"""Expected numbers were counted by hand in renewals.csv and events.csv, not taken from the engine."""

import copy

import pytest

from releasedesk import release, sample

ALL = ["CR-101", "CR-102", "CR-103", "CR-104", "CR-105", "CR-106"]
LETTER, FEED = "powerautomate/Renewal_letter.json", "powerautomate/Carrier_bind_feed.json"
PRIORITY, REPORT = "salesforce/flows/Renewal_Set_Priority.flow-meta.xml", "powerbi/Renewals.tmdl"


@pytest.fixture
def ws():
    return sample.workspace()


def check(ws, included, fixes=()):
    return release.analyse(ws, list(included), set(fixes))


def kinds(report):
    return sorted((i["kind"], i["file"]) for i in report["issues"])


def test_the_org_as_it_is_has_no_issue(ws):
    r = check(ws, [])
    assert r["issues"] == [] and r["not_checked"] == []
    assert r["today"] == {"emails": 20, "tasks": 8}


def test_a_renamed_stage_stops_the_letter_without_an_error(ws):
    letter = next(i for i in check(ws, ["CR-101"])["issues"] if i["file"] == LETTER)
    assert letter["loud"] is False
    assert (len(letter["records"]), letter["premium"]) == (20, 850_000)
    assert "Quoted" in letter["line_text"]


def test_a_renamed_stage_bends_the_report(ws):
    report = next(i for i in check(ws, ["CR-101"])["issues"] if i["file"] == REPORT)
    assert report["loud"] is False
    assert "1,636,500" in report["detail"] and "1,037,000" in report["detail"]


def test_the_fix_for_the_rename_brings_every_letter_back(ws):
    first = check(ws, ["CR-101"])
    fixes = {i["fix"]["id"] for i in first["issues"]}
    r = check(ws, ["CR-101"], fixes)
    assert r["issues"] == [] and r["verdict"] == "go"
    assert r["after"]["emails"] == 20
    assert r["hours"]["Ines"]["used"] == 3  # 2 for the change, half an hour for each of two files


def test_a_new_rule_refuses_the_carrier_feed_and_has_no_automatic_fix(ws):
    r = check(ws, ["CR-102"])
    (issue,) = r["issues"]
    assert (issue["kind"], issue["file"], issue["loud"]) == ("refused", FEED, True)
    assert (len(issue["records"]), issue["premium"]) == (8, 251_800)
    assert issue["fix"] is None and "8 tasks" in issue["detail"]
    assert r["after"]["tasks"] == 0


def test_the_second_copy_of_a_flow_wipes_out_the_first(ws):
    (issue,) = check(ws, ["CR-103", "CR-104"])["issues"]
    assert (issue["kind"], issue["file"], issue["changes"]) == ("overwritten", PRIORITY, ["CR-103", "CR-104"])
    r = check(ws, ["CR-103", "CR-104"], {issue["fix"]["id"]})
    assert r["issues"] == []
    merged = r["fixes"][0]["after"]
    assert "40000.0" in merged and "Set_Team" in merged


def test_two_automations_that_disagree_never_settle(ws):
    (issue,) = check(ws, ["CR-105"])["issues"]
    assert (issue["kind"], len(issue["records"]), issue["premium"]) == ("loop", 10, 450_200)
    assert issue["goes_away_with"] == ["CR-103"]
    assert check(ws, ["CR-103", "CR-105"])["issues"] == []


def test_the_overwrite_brings_the_loop_back(ws):
    r = check(ws, ["CR-103", "CR-104", "CR-105"])
    assert {i["kind"] for i in r["issues"]} == {"overwritten", "loop"}
    fix = next(i["fix"]["id"] for i in r["issues"] if i["fix"])
    assert check(ws, ["CR-103", "CR-104", "CR-105"], {fix})["issues"] == []


def test_a_field_only_the_report_uses(ws):
    (issue,) = check(ws, ["CR-106"])["issues"]
    assert (issue["kind"], issue["file"], issue["loud"]) == ("missing field", REPORT, True)
    r = check(ws, ["CR-106"], {issue["fix"]["id"]})
    assert r["issues"] == [] and "Legacy" not in r["fixes"][0]["after"]


def test_best_release_follows_the_hours(ws):
    # Ines 101+103 = 2+1+1.5 = 4.5 of 5. Tobias 105 = 2.5; 104 with its merge would make 5.5 of 5.
    best = release.best(ws)
    assert (best["included"], best["saves"]) == (["CR-101", "CR-103", "CR-105"], 10)
    assert [x["id"] for x in best["left_out"]] == ["CR-102", "CR-104", "CR-106"]
    assert "Carrier bind feed" in best["left_out"][0]["why"]
    assert best["left_out"][1]["why"] == "Tobias would need 5.5 hours and has 5."
    assert best["left_out"][2]["why"] == "Ines would need 5.5 hours and has 5."
    ws["admins"]["Tobias"] = 6
    assert release.best(ws)["included"] == ["CR-101", "CR-103", "CR-104", "CR-105"]
    ws["admins"] = {"Ines": 0, "Tobias": 0}
    assert release.best(ws)["included"] == []


def test_a_person_can_repair_what_has_no_automatic_fix(ws):
    feed = ws["org"][FEED].replace('"item/Stage__c": "Bound"', '"item/Stage__c": "Bound", "item/Policy_Number__c": "P-1"')
    ws["changes"][1]["files"][FEED] = feed
    assert check(ws, ["CR-102"])["issues"] == []


def test_a_file_it_cannot_follow_is_not_called_safe(ws):
    odd = ws["org"][LETTER].replace(
        "equals(triggerOutputs()?['body/Stage__c'], 'Quoted')", "startsWith(triggerOutputs()?['body/Stage__c'], 'Q')"
    )
    ws["changes"][0]["files"][LETTER] = odd
    r = check(ws, ["CR-101"])
    assert r["verdict"] != "go"
    assert any("startsWith" in n["why"] for n in r["not_checked"])


@pytest.mark.parametrize("bad", ["", "{", "[]", '{"properties": 1}', "<x>"])
def test_broken_files_become_a_message(ws, bad):
    ws["changes"][0]["files"][LETTER] = bad
    r = check(ws, ["CR-101"])
    assert r["verdict"] != "go" and r["not_checked"]


def test_an_entity_bomb_is_refused(ws):
    ws["org"][PRIORITY] = '<!DOCTYPE a [<!ENTITY b "bbbb">]><Flow>&b;</Flow>'
    assert any("DOCTYPE" in n["why"] for n in check(ws, [])["not_checked"])


def test_analysis_does_not_change_the_workspace(ws):
    before = copy.deepcopy(ws)
    check(ws, ALL)
    release.best(ws)
    assert ws == before


def test_everything_as_requested(ws):
    r = check(ws, ALL)
    assert r["verdict"] == "stop"
    assert kinds(r) == sorted(
        [
            ("silent value", LETTER),
            ("silent value", REPORT),
            ("refused", FEED),
            ("overwritten", PRIORITY),
            ("loop", "powerautomate/High_premium_alert.json"),
            ("missing field", REPORT),
        ]
    )


def test_the_letter_count_is_whole_even_when_other_faults_hit_the_same_renewals(ws):
    letter = next(i for i in check(ws, ALL)["issues"] if i["file"] == LETTER)
    assert (len(letter["records"]), letter["premium"]) == (20, 850_000)


def test_an_unreadable_field_file_is_not_reported_as_a_deleted_field(ws):
    path = "salesforce/objects/Renewal__c/fields/Stage__c.field-meta.xml"
    ws["changes"][0]["files"][path] = "<broken"
    r = check(ws, ["CR-101"])
    assert [n["file"] for n in r["not_checked"]] == [path]
    assert not [i for i in r["issues"] if i["kind"] == "missing field"]
    assert r["verdict"] != "go"


@pytest.mark.parametrize(
    ("spoil", "word"),
    [
        (lambda w: w.update(events=""), "no event"),
        (lambda w: w.update(records="Id\n"), "no record"),
        (lambda w: w.update(events=w["events"].replace("RN-2003,", "RN-9999,")), "RN-9999"),
        (lambda w: w.update(events=w["events"] + "RN-2003,user,Stage__c,Lost\n"), "more than once"),
        (lambda w: w.update(events=w["events"].replace("Carrier_bind_feed", "Other_feed")), "Other_feed"),
        (lambda w: w.update(events=w["events"].replace("Next_Step__c", "Typo__c")), "already fail today"),
        (lambda w: w.update(records=w["records"].replace("RN-2002,", ",")), "without an Id"),
    ],
)
def test_no_all_clear_when_the_week_cannot_be_run(ws, spoil, word):
    spoil(ws)
    r = check(ws, ["CR-103"])
    assert r["verdict"] == "unsure"
    assert any(word in n["why"] for n in r["not_checked"])


def test_a_change_that_silences_its_own_flow_is_shown(ws):
    ws["changes"][1]["files"] = {LETTER: ws["org"][LETTER].replace("'Quoted'", "'Lost'")}
    texts = {c["text"]: c["records"] for c in check(ws, ["CR-102"])["confirm"]}
    assert texts["Renewal letter to client: no longer sends an email it sent before"] == 20


def test_records_that_keep_the_old_value_are_counted(ws):
    ws["changes"][0]["replaces"] = []
    r = check(ws, ["CR-101"])
    letter = next(i for i in r["issues"] if i["file"] == LETTER)
    assert "16 records still hold it" in letter["detail"]
    # The premium in the report is the same, so it must not be called wrong.
    assert not [i for i in r["issues"] if "wrong number" in i["title"]]


def test_a_change_that_saves_nothing_gets_a_true_reason(ws):
    ws["changes"][4]["saves"], ws["admins"]["Tobias"] = 0, 10
    best = release.best(ws)
    assert next(x for x in best["left_out"] if x["id"] == "CR-105")["why"].startswith("It would add no saved hours")


def test_a_loop_names_the_fix_of_another_problem_that_ends_it(ws):
    issues = check(ws, ALL)["issues"]
    loop = next(i for i in issues if i["kind"] == "loop")
    assert loop["fix"]["title"] == "Combine CR-103 and CR-104 into one file"
    assert "loop" not in {i["kind"] for i in check(ws, ALL, {loop["fix"]["id"]})["issues"]}
    assert next(i for i in issues if i["kind"] == "refused")["fix"] is None
