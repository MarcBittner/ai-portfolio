"""The sample estate, wave by wave, against what a person reads out of the files."""
import json
import re

import pytest

from cutover import change, estate, fix, rehearse
from cutover.net import InputError

DESK = r"10.20.3.77 to 10.30.20.15 tcp/1433 as CORP\finance-ops"
SHARE = "10.40.200.30 to 10.30.10.60 tcp/445"


def run(files, decisions=None):
    return rehearse.rehearse(estate.load(files), decisions or {})


def names(rows):
    return [r["key"] for r in rows]


def all_rules(files, decisions=None):
    for w in (1, 2, 3, 4):
        files = fix.write_rules(files, w, decisions or {})["files"]
    return files


def test_today_everything_works(files):
    assert run(files)["down"] == []


def test_each_wave_names_what_it_would_stop(files):
    waves = run(files)["waves"]
    assert [names(w["stops"]) for w in waves] == [
        [],
        ["Calls on desk phones", "Care plan service", "Call recordings", "Month-end employer billing file"],
        ["Record app, acquired office", "Name lookup, acquired office"],
        ["Directory sync to Azure", "Quarterly eligibility reload"],
    ]
    assert [names(w["strays"]) for w in waves] == [[], [DESK], [SHARE], []]
    assert [w["verdict"] for w in waves] == ["GO", "HOLD", "HOLD", "HOLD"]


def why(files, wave, key):
    row = next(s for s in run(files)["waves"][wave - 1]["stops"] if s["key"] == key)
    return row["traces"][0]["hops"][-1]["device"], row["traces"][0]["why"]


def test_the_reason_names_the_mistake(files):
    assert why(files, 2, "Calls on desk phones") == (
        "fw-campus", r"The rule on line 47 asks for a login in CORP\care-coordinators. This traffic carries no login.")
    assert why(files, 2, "Call recordings") == ("fw-campus", "The right permit exists on line 42, but the deny on line 40 comes first.")
    assert why(files, 2, "Care plan service") == (
        "aws", "The rule for this service allows 10.21.0.0/18, and this traffic comes from 10.20.2.40.")
    assert why(files, 3, "Record app, acquired office") == (
        "fw-colo", "The rule on line 71 names 10.40.17.22, the address before translation. Here the traffic arrives as 100.64.17.22.")
    assert "allows tcp 88, 135, 389, 445, not tcp 49152" in why(files, 4, "Directory sync to Azure")[1]


def test_line_numbers_in_the_reasons_are_the_lines_of_the_file(files):
    campus = files["fw-campus.cfg"].splitlines()
    assert "deny ip any object-group MEMBER-DATA" in campus[39] and "call-supervisors" in campus[41]
    assert "eq 5061" in campus[46]


def test_a_monthly_job_is_checked_although_the_log_never_shows_it(files):
    row = next(s for s in run(files)["waves"][1]["stops"] if s["key"].startswith("Month-end"))
    assert row["evidence"]["kind"] == "too short" and row["evidence"]["sessions"] == 0
    assert "once a month and the log covers 21 days" in row["evidence"]["text"]


def test_evidence_counts_weekdays_by_hand(files):
    row = next(s for s in run(files)["waves"][1]["stops"] if s["key"] == "Call recordings")
    assert row["evidence"]["text"] == "seen on 15 of 21 days, last 2026-12-21"


def test_written_rules_turn_every_wave_to_go(files):
    waves = run(all_rules(files), {DESK: "stop", SHARE: "stop"})["waves"]
    assert [(w["verdict"], names(w["stops"])) for w in waves] == [("GO", [])] * 4


def test_written_rules_leave_no_more_doors_open_than_the_waves_would_without_them(files):
    bare, full = run(files)["waves"], run(all_rules(files))["waves"]
    assert [w["doors"]["open"] for w in full] == [w["doors"]["open"] for w in bare] == [231, 51, 1, 1]


def test_a_later_wave_waits_for_the_one_before(files):
    one = fix.write_rules(files, 3, {})["files"]
    w = run(one, {SHARE: "stop"})["waves"][2]
    assert w["verdict"] == "WAITS" and w["reasons"] == ["ready itself, but wave 2 has to go first"]


def test_a_permit_any_any_is_a_hold_even_where_it_keeps_a_service_alive(files):
    remark = "access-list STAFF-IN remark cutover wave 2"
    files["fw-campus.cfg"] = files["fw-campus.cfg"].replace(remark, "access-list STAFF-IN extended permit ip any any\n" + remark)
    w = run(files)["waves"][1]
    assert "Call recordings" not in names(w["stops"])
    assert {c["name"] for c in w["checks"] if not c["ok"]} == {"Verified", "Segmented", "Logged"} and w["verdict"] == "HOLD"


def test_a_wave_without_marked_lines_stops_nothing_and_is_a_hold(files):
    files = {n: t.replace("cutover wave 2", "kept for now") for n, t in files.items()}
    w = run(files)["waves"][1]
    assert w["stops"] == [] and w["verdict"] == "HOLD" and "this wave removes nothing" in " ".join(w["reasons"])


def test_an_unlisted_connection_needs_a_decision(files):
    fixed = fix.write_rules(files, 2, {})["files"]
    assert run(fixed)["waves"][1]["verdict"] == "DECIDE"
    assert run(fixed, {DESK: "stop"})["waves"][1]["verdict"] == "GO"
    assert run(fixed, {DESK: "keep"})["waves"][1]["verdict"] == "HOLD"


def test_keep_writes_one_host_rule_with_an_end_date(files):
    got = fix.write_rules(files, 2, {DESK: "keep"})
    assert run(got["files"], {DESK: "keep"})["waves"][1]["verdict"] == "GO"
    text = got["files"]["fw-campus.cfg"]
    assert "time-range KEEP-2027-02-15\n absolute end 23:59 15 February 2027" in text
    assert (r"permit tcp user-group CORP\\finance-ops host 10.20.3.77 host 10.30.20.15 eq 1433 log time-range KEEP-2027-02-15") in text
    e = estate.load(got["files"])
    c = next(i for i in rehearse.items_of(e) if i.key == DESK).cases[0]
    assert e.trace(c.packet, c.at, "2027-02-15", 4).result == "permit"
    assert e.trace(c.packet, c.at, "2027-02-16", 4).result == "deny"


def test_a_rule_by_address_alone_is_refused_for_staff_without_a_login(files):
    files["flows.csv"] += "2026-12-02,fw-campus/staff,10.20.3.78,10.30.20.15,tcp,1433,,4\n"
    key = "10.20.3.78 to 10.30.20.15 tcp/1433"
    got = fix.write_rules(files, 2, {key: "keep"})
    assert [r["key"] for r in got["left"]] == [key] and "trust the location again" in got["left"][0]["why"]


def test_a_rule_that_covers_half_a_segment_is_found(files):
    files["fw-campus.cfg"] = files["fw-campus.cfg"].replace(
        "nurse-clinicians 10.20.0.0 255.255.240.0 host 10.30.10.10", "nurse-clinicians 10.20.0.0 255.255.248.0 host 10.30.10.10")
    row = next(s for s in run(files)["waves"][1]["stops"] if s["key"] == "Member record app")
    assert row["part"] is True and row["traces"][0]["src"] == "10.20.8.10"


def scripts(files, decisions=None):
    draft = all_rules(files, decisions)
    return draft, [change.script(files, draft, w)["parts"] for w in (1, 2, 3, 4)]


def acl_text(text):
    return [" ".join(line.split()) for line in text.splitlines() if line.startswith("access-list ")]


def test_the_scripts_in_turn_lead_to_the_last_state_and_back(files):
    draft, waves = scripts(files, {DESK: "keep"})
    for fw in ("fw-campus", "fw-colo", "fw-acquired"):
        lists = {}
        for line in acl_text(files[fw + ".cfg"]):
            lists.setdefault(line.split()[1], []).append(line)
        start = {k: list(v) for k, v in lists.items()}
        undo = []
        for parts in waves:
            for p in [p for p in parts if p["device"] == fw]:
                undo.append(p["back"])
                play(lists, p["forward"])
        want = acl_text(draft[fw + ".cfg"])
        assert not any("cutover wave" in line for v in lists.values() for line in v)
        assert {line for v in lists.values() for line in v} <= set(want)
        for back in reversed(undo):
            play(lists, back)
        assert lists == start


def play(lists, commands):
    for c in commands:
        m = re.match(r"(no )?access-list (\S+) ", c)
        if m:
            lists[m[2]] = change.play(lists[m[2]], [c])


def test_no_service_stops_between_two_commands(files):
    """Runs the wave 2 script one command at a time and asks for each service after every command."""
    draft, waves = scripts(files)
    head = {fw: files[fw + ".cfg"] for fw in ("fw-campus", "fw-colo")}
    for p in [p for p in waves[1] if p["device"] in head]:
        for part in ("forward", "back"):
            state = draft if part == "back" else files
            lists = {}
            for line in acl_text(files[p["device"] + ".cfg"]):
                lists.setdefault(line.split()[1], []).append(line)
            if part == "back":
                play(lists, p["forward"])
            for c in p[part]:
                play(lists, [c])
                rest = [x for x in head[p["device"]].splitlines() if not x.startswith("access-list ")]
                at = next(k for k, x in enumerate(rest) if x.startswith("access-group "))
                # Remarks go, so that the lines under test are not taken away by the rehearsal itself.
                rest[at:at] = [x for v in lists.values() for x in v if " remark " not in x]
                trial = state | {"aws.json": files["aws.json"], p["device"] + ".cfg": "\n".join(rest)}
                assert run(trial)["down"] == [], c


def test_moving_a_line_removes_it_first(files):
    old = [("access-list A extended permit tcp any any eq 1", 0, 0), ("access-list A extended deny ip any any", 0, 0)]
    both = change.merged(old, old[::-1], 1)
    commands = change.access_list(both)
    assert commands[0].startswith("no ") and change.play([x[0] for x in old], commands) == [x[0] for x in old[::-1]]


def test_a_hand_edit_is_in_the_script_of_the_wave_you_look_at(files):
    draft = dict(files)
    line = "access-list VOICE-IN extended permit tcp 10.20.32.0 255.255.252.0 host 10.30.10.99 eq 443 log"
    draft["fw-campus.cfg"] = files["fw-campus.cfg"].replace("access-group VOICE-IN", line + "\naccess-group VOICE-IN")
    for wave in (1, 2):
        part = next(p for p in change.script(files, draft, wave)["parts"] if p["device"] == "fw-campus")
        assert any("10.30.10.99" in c and " line " in c for c in part["forward"])


def test_a_change_outside_the_lists_is_said_and_not_scripted(files):
    draft = files | {"fw-colo.cfg": files["fw-colo.cfg"].replace("host 10.30.20.15", "host 10.30.20.16")}
    part = next(p for p in change.script(files, draft, 1)["parts"] if p["device"] == "fw-colo")
    assert part["forward"] == [] and "not in this script" in part["notes"][0]


@pytest.mark.parametrize(("file", "old", "new", "why"), [
    ("plan.yaml", "ports: tcp/554", "ports: 554", "write ports as"),
    ("plan.yaml", "from: Building devices", "from: Moon base", "Moon base"),
    ("plan.yaml", "at: aws,", "at: gcp,", "gcp is in none of the files"),
    ("plan.yaml", "waves:", "waves: [", "cannot be read as YAML"),
    ("plan.yaml", "date: 2027-01-16", "date: soon", "not a date"),
    ("flows.csv", "2026-12-01,fw-campus/staff,10.20.1.14", "2026-12-01,fw-campus/staff,10.20.1.999", "flows.csv line 2"),
    ("flows.csv", "day,ingress", "date,ingress", "columns must be"),
    ("azure.json", '"priority": 200', '"priority": 99', "Azure takes 100 to 4096"),
    ("aws.json", '"IpProtocol"', '"Proto"', "IpProtocol"),
    ("aws.json", "{", "", "not JSON"),
])
def test_input_that_cannot_be_used_says_where(files, file, old, new, why):
    assert old in files[file]
    files[file] = files[file].replace(old, new, 1)
    with pytest.raises(InputError, match=re.escape(why)):
        run(files)


def test_a_right_permit_below_a_deny_is_moved_and_not_written_twice(files):
    """An ASA refuses a second copy of a line, so a copy would leave the service without a rule on the night."""
    got = fix.write_rules(files, 2, {})
    lines = [x for x in acl_text(got["files"]["fw-campus.cfg"]) if "call-supervisors" in x]
    assert len(lines) == 1
    assert [a["key"] for a in got["added"] if a["moved"]] == ["Call recordings"]
    assert "line 42 moves above the deny on line 40" in next(a["note"] for a in got["added"] if a["moved"])
    assert "remark supervisors review calls" not in got["files"]["fw-campus.cfg"]


def test_the_move_is_in_the_script_of_its_own_wave_only(files):
    draft = all_rules(files)
    for wave in (1, 2, 3, 4):
        parts = [p for p in change.script(files, draft, wave)["parts"] if p["device"] == "fw-campus"]
        for side in ("forward", "back"):
            about = [c for p in parts for c in p[side] if "call-supervisors" in c]
            assert [c.startswith("no ") for c in about] == ([True, False] if wave == 2 else [])


def test_a_second_copy_of_a_line_is_refused_as_the_asa_does():
    have = ["access-list A extended permit tcp any any eq https log"]
    with pytest.raises(InputError, match="second copy"):
        change.play(have, ["access-list A line 1 extended permit tcp any any eq 443"])


def test_a_change_to_a_group_reference_in_aws_is_said_and_not_scripted(files):
    data = json.loads(files["aws.json"])
    data["SecurityGroups"][0]["IpPermissions"].append(
        {"IpProtocol": "tcp", "FromPort": 22, "ToPort": 22, "UserIdGroupPairs": [{"GroupId": "sg-backup"}]})
    part = next(p for p in change.script(files, files | {"aws.json": json.dumps(data)}, 1)["parts"] if p["device"] == "aws")
    assert part["forward"] == [] and "not in this script" in part["notes"][0]


def test_the_answer_for_staff_is_checked_at_their_first_firewall(files):
    check = next(c for c in run(files)["waves"][1]["checks"] if c["name"] == "Verified")
    assert check["ok"] and "first firewall" in check["text"]


@pytest.mark.parametrize(("file", "change_to", "why"), [
    ("plan.yaml", lambda t: "x: &x [1]\ny: *x\n" + t, "aliases"),
    ("plan.yaml", lambda t: "[" * 3000, "nested"),
    ("plan.yaml", lambda t: t.replace("number: 1", "number: .inf"), "plan.yaml"),
    ("aws.json", lambda t: "[" * 100000, "nested"),
    ("fw-campus.cfg", lambda t: "object-group network Z\n network-object host 1.1.1.1\n" + " group-object Z\n" * 3 + t, "contains itself"),
    ("fw-campus.cfg", lambda t: "object-group network Z0\n network-object host 1.1.1.1\n" + "".join(
        f"object-group network Z{i + 1}\n" + f" group-object Z{i}\n" * 9 for i in range(8)) + t, "more than"),
    ("fw-campus.cfg", lambda t: t + "access-list X extended permit ip any any\n" * 3001, "at most 3000"),
])
def test_input_that_grows_without_end_is_refused(files, file, change_to, why):
    files[file] = change_to(files[file])
    with pytest.raises(InputError, match=re.escape(why)):
        run(files)
