"""The six requests and the rules about pairs of rights."""
import pytest

from teamonboard.plan import make_plan
from teamonboard.reading import read_request
from teamonboard.rights import all_rights
from teamonboard.world import load_requests, load_world

REQUESTS = {r.id: r for r in load_requests()}


def plan_for(rid, given, world=None):
    return make_plan(world or load_world(), REQUESTS[rid], given)


@pytest.mark.parametrize("rid,asked,vague", [
    ("surgery", ["drive_search", "web_search", "event_task"], False),
    ("radiology", ["file_upload"], True),
    ("pharmacy", ["file_upload", "data_analysis", "web_search"], False),
    ("nurse_education", ["image_gen", "web_search", "scheduled_task"], False),
    ("billing", ["mail_read", "web_search"], False),
    ("research", ["agent", "drive_search"], False),
])
def test_written_rules_read_each_request(rid, asked, vague):
    got = read_request(REQUESTS[rid].text)
    assert sorted(got.settings) == sorted(asked)
    assert bool(got.unclear) is vague


def test_own_role_without_patient_file_holders_serves_eleven_and_holds_three():
    p = plan_for("surgery", "own_without")
    assert (p.get_all, p.waiting, p.outsiders) == (11, 3, 0)
    task = p.line("event_task")
    assert task.on_for == 11 and task.held_for == 3 and task.approvers == ["privacy"]
    assert p.line("drive_search").on_for == 14
    assert p.standout.setting == "event_task"


def test_own_role_for_the_whole_team_holds_the_task_for_everyone():
    p = plan_for("surgery", "own")
    assert (p.get_all, p.waiting, p.outsiders) == (0, 14, 0)
    assert p.line("event_task").state == "waiting"
    assert p.line("drive_search").state == "on"


def test_the_shared_role_would_reach_212_people_in_five_other_teams():
    p = plan_for("surgery", "shared")
    line = p.line("web_search")
    assert (line.would_reach, line.would_reach_teams) == (212, 5)
    assert p.get_all == 0 and p.outsiders == 0 and not p.ops


@pytest.mark.parametrize("rid", REQUESTS)
@pytest.mark.parametrize("given", ["shared", "own", "own_without"])
def test_applying_a_plan_never_breaks_a_rule_and_gives_outsiders_nothing(rid, given):
    from teamonboard.changes import State, switch_on
    from teamonboard.plan import breaks

    state = State(load_world())
    before = all_rights(state.world)
    p = plan_for(rid, given, state.world)
    if p.ops:
        switch_on(state, p)
    after = all_rights(state.world)
    for pid in after:
        assert breaks(state.world, after[pid]) <= breaks(state.world, before[pid]), pid
        if state.world.people[pid].team != REQUESTS[rid].team:
            assert after[pid] == before[pid], pid


def test_a_request_for_what_is_already_there_changes_nothing_for_it():
    line = plan_for("pharmacy", "own").line("file_upload")
    assert line.state == "on" and line.already


def test_vague_words_become_a_question_and_never_a_setting():
    p = plan_for("radiology", "own")
    assert p.questions and "everything radiology has" in p.questions[0]
    assert [x.setting for x in p.lines] == ["file_upload"]


def test_lockdown_is_reported_as_off_for_that_person():
    line = plan_for("nurse_education", "own_without").line("web_search")
    assert line.lockdown == 1 and line.on_for == 15 and line.held_for == 2


def test_the_mail_connector_waits_for_its_owner():
    assert plan_for("billing", "own_without").line("mail_read").approvers == ["owner"]
