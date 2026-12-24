import pytest
import yaml

from respin import plan
from respin.files import FileError, add_results, load

ALL = ["c3-heron", "c3-kite", "c2-kite", "ios26-kite", "ios18-kite", "pixel-kite"]


def walk(files, *steps):
    for s in steps:
        out = plan.play(files) if s == "play" else plan.change(files, s)
        files = out["files"]
    return files, out["report"]


def titles(r):
    return [p["title"] for p in r["problems"]]


def test_the_guided_path_ends_ready_to_sign(files):
    r = plan.report(files)
    assert (r["verdict"], r["tracker"], r["counts"]) == ("hold", {"passed": 67, "all": 67}, 6)
    f, r = walk(files, "out:ch-228")
    assert (r["candidate"], r["counts"], r["open"], r["known"]) == ("RC5", 30, 37, ["MOB-398", "MOB-405"])
    assert "the tests on C2 take 10.5 hours, and the one unit can work 10 hours" in r["problems"][0]["why"]
    f, r = walk(f, "borrow:C2")
    assert r["verdict"] == "track" and r["end"] == "Tue 09:15"
    f, r = walk(f, "play")
    assert titles(r) == ["Update from 26.2 failed on C2 with Kite"]
    f, r = walk(f, "step:C2:26.2:26.4")
    assert r["verdict"] == "sign"
    text = plan.post(f)["text"]
    assert "READY TO SIGN" in text and "Fixed: MOB-412" in text and "Proven on C3" in text
    assert "36 were run on it, 30 carry over" in text and "C2 on 26.2 must take 26.4 first" in text


def test_comments_and_other_lines_survive_the_edits(files):
    f, _ = walk(files, "out:ch-228", "borrow:C2")
    kept = [x for x in files["release"].splitlines() if not x.startswith("borrowed")]
    assert all(x in f["release"].splitlines() for x in kept)


def test_the_safety_fix_cannot_be_left_out(files):
    row = next(o for o in plan.report(files)["options"] if o["label"] == "Leave ch-231 out")
    assert row["fix"] == "" and row["cost"] == "Brings back MOB-412. It touches flight safety."
    with pytest.raises(FileError):
        plan.change(files, "out:ch-231")


@pytest.mark.parametrize("old,new,reason", [
    (",0.4,", ",5.1,", "the limit is 5"), ("Close the map and open it again", "", "no workaround"), ("major", "safety", "flight safety")])
def test_what_may_not_ship_as_a_known_issue(files, old, new, reason):
    files["issues"] = files["issues"].replace(old, new)
    row = next(o for o in plan.report(files)["options"] if o["label"].startswith("Leave ch-228 out"))
    assert row["fix"] == "" and reason in row["cost"]


def test_a_known_issue_against_the_rules_holds_the_release(files):
    files["issues"] = files["issues"].replace("minor,,Keep the screen on until the sync ends", "minor,,")
    assert "MOB-405 is marked as a known issue, against the rules" in titles(plan.report(files))


def test_an_issue_without_a_fix_needs_a_decision(files):
    files["issues"] = files["issues"].replace("0,ship as known issue", "0,")
    r = plan.report(files)
    assert "MOB-405 is open and has no decision" in titles(r)
    assert "MOB-405 is open and has no decision" not in titles(plan.change(files, "known:MOB-405")["report"])


def test_an_update_cannot_step_through_a_version_that_did_not_pass(files):
    f, _ = walk(files, "out:ch-228", "borrow:C2", "play")
    r = plan.record(f, "update-26.4", "c2-kite", "failed")["report"]
    assert not [x for p in r["problems"] for x in p["fixes"] if x["id"].startswith("step")]
    f, _ = walk(f, "step:C2:26.2:26.4")
    assert plan.record(f, "update-26.4", "c2-kite", "failed")["report"]["verdict"] == "hold"


def test_a_failure_with_a_known_issue_and_a_workaround_does_not_block(files):
    f, _ = walk(files, "out:ch-228", "borrow:C2", "play", "step:C2:26.2:26.4")
    assert plan.record(f, "media", "ios18-kite", "failed")["report"]["verdict"] == "sign"
    assert plan.record(f, "media", "ios26-kite", "failed")["report"]["verdict"] == "hold"


def test_a_second_respin_keeps_its_own_name_and_voids_again(files):
    f, _ = walk(files, "out:ch-228", "borrow:C2", "play")
    f, r = walk(f, "hold:C2")
    f["release"] = f["release"].replace("  RC5: [ch-219, ch-224, ch-231]", "  RC6: [ch-219, ch-231]\n  RC5: [ch-219, ch-224, ch-231]")
    r = plan.report(f)
    again = {c["case"] for c in r["cells"] if c["state"] == "again"}
    assert r["candidate"] == "RC6" and "sign-in" in again and "lost-link" not in again


def test_no_result_can_be_entered_before_the_build_exists(files):
    f, _ = walk(files, "out:ch-228")
    with pytest.raises(FileError, match="not ready before Mon 10:00"):
        plan.record(f, "maps", "c3-kite", "passed")


def test_holding_every_controller_back_is_not_a_release(files):
    names = '["C3", "C2", "iPhone iOS 26", "iPhone iOS 18", "Pixel"]'
    files["release"] = files["release"].replace("held_back: []", f"held_back: {names}")
    r = plan.report(files)
    assert r["verdict"] == "hold" and "Every controller is held back" in titles(r)


def test_every_offered_step_can_be_taken(files):
    for f in (files, walk(files, "out:ch-228")[0], walk(files, "out:ch-228", "borrow:C2", "play")[0]):
        for x in plan._choices(load(f)):
            assert plan.change(f, x["id"])["report"]


@pytest.mark.parametrize("name,old,new,says", [
    ("release", "go_no_go: 2027-03-16", "go_no_go: 2027-03-14", "later than now"),
    ("release", "touches: [storage]", "touches: [storge]", "'storge'"),
    ("release", "Chi: bench", "Chi: chef", "pilot or bench"),
    ("release", "C3: 2", "C3: two", "units: 'C3'"),
    ("release", "  RC3: [", "  RC4: [", "a second time"),
    ("cases", "minutes: 150", "minutes: -5", "minutes"),
    ("cases", "covers: [map-tiles]", "covers: []", "covers no module"),
    ("results", "maps,c3-kite,RC3,passed", "maps,c3-kite,RC9,passed", "Build 'RC9'"),
    ("results", "maps,c3-kite,RC3,passed", "maps,c3-kite,RC3,ok", "passed or failed"),
    ("results", "Case,Config", "Test,Config", "no column 'Case'"),
    ("issues", ",0.4,", ",lots,", "Crashes per 1000"),
])
def test_a_wrong_file_is_explained(files, name, old, new, says):
    assert old in files[name]
    files[name] = files[name].replace(old, new, 1)
    with pytest.raises(FileError, match=says):
        plan.report(files)


def signed(files):
    return walk(files, "out:ch-228", "borrow:C2", "play", "step:C2:26.2:26.4")[0]


def test_a_known_issue_does_not_excuse_a_fix_that_failed(files):
    f = signed(files)
    f["release"] = f["release"].replace("  RC5: [ch-219, ch-224, ch-231]", "  RC5: [ch-219, ch-224, ch-228, ch-231]")
    rows = [(c, k, "RC5", "passed") for c, case in load(f).cases.items() for k in case.on]
    f["results"] = add_results(f["results"], rows)
    assert plan.report(f)["verdict"] == "sign"
    f["results"] = add_results(f["results"], [("maps", "c3-kite", "RC5", "failed")])
    r = plan.report(f)
    assert r["verdict"] == "hold" and titles(r) == ["Offline maps failed on C3 with Kite"]
    assert "ch-228, the fix for MOB-398, is in RC5" in r["problems"][0]["why"]


@pytest.mark.parametrize("steps", ['["C2 26.2 through 26.4", "C2 26.4 through 26.2"]', '["C2 26.4 through 26.2"]'])
def test_an_update_steps_only_through_a_newer_version(files, steps):
    files["release"] = files["release"].replace("stepped_updates: []", f"stepped_updates: {steps}")
    with pytest.raises(FileError, match="26.2 is not newer than 26.4"):
        plan.report(files)


def test_an_update_steps_only_through_a_version_tested_on_that_controller(files):
    f = signed(files)
    f["cases"] = f["cases"].replace('runs_on: [c3-heron, c2-kite], every_build: true, from: "26.4"', 'runs_on: [c3-heron], every_build: true, from: "26.4"')
    with pytest.raises(FileError, match="no update test from 26.4 runs on c2-kite"):
        plan.report(f)


def test_a_config_without_any_test_holds_the_release(files):
    f = signed(files)
    f["release"] = f["release"].replace("  pixel-kite:", "  pixel-heron: {controller: Pixel, vehicle: Heron}\n  pixel-kite:")
    cases = {k: {**v, "runs_on": list(v.get("runs_on", ALL)), "from": str(v.get("from", ""))} for k, v in yaml.safe_load(files["cases"]).items()}
    f["cases"] = yaml.safe_dump(cases)
    assert plan.report(files | {"cases": f["cases"]})["counts"] == 6
    r = plan.report(f)
    assert r["verdict"] == "hold" and "No test runs on Pixel with Heron" in titles(r)


def test_a_version_such_as_26_10_keeps_its_zero(files):
    f = {k: v.replace('"26.4"', "26.10").replace("RC4", "27.10").replace("RC3", "27.9") for k, v in files.items()}
    rel = load(f)
    assert rel.candidate == "27.10" and rel.cases["update-26.4"].from_version == "26.10"


def test_change_names_that_yaml_reads_otherwise_survive_a_new_build(files):
    f = {k: v.replace("ch-224", '"#224"' if k == "release" else "#224") for k, v in files.items()}
    f, r = walk(f, "out:ch-228")
    assert "#224" in load(f).builds["RC5"] and r["counts"] == 30


def test_the_post_says_when_its_results_are_invented(files):
    f = walk(files, "out:ch-228", "borrow:C2")[0]
    assert "invented" not in plan.post(f)["text"]
    assert "Do not send" in plan.post(walk(f, "play")[0])["text"]


def test_a_failed_test_that_ships_as_a_known_issue_is_counted_apart(files):
    r = plan.record(signed(files), "media", "ios18-kite", "failed")["report"]
    assert (r["verdict"], r["counts"], r["excused"]) == ("sign", 65, 1)
    text = plan.post(plan.record(signed(files), "media", "ios18-kite", "failed")["files"])["text"]
    assert "65 of 66 results count" in text and "1 failed test ships as a known issue" in text
