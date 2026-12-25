"""Rule against attack, the refused merge check, the fix and the recovery."""
import pytest

from siblinghunt import attack, catalog
from siblinghunt.desk import Desk, Refused, knows_report, missed_by
from siblinghunt.rule import DRAFT, draft_from_fix

LEAKS = {"translate_doc", "compare_docs", "cite_sources", "draft_reply", "forward_thread", "prep_meeting", "extract_table"}


@pytest.fixture
def desk():
    return Desk()


def verdicts(desk):
    return {t["name"]: t["verdict"] for t in desk.view()["tools"]}


def test_attack_finds_the_seven_leaks_by_running_the_tools():
    assert {n for n, src in catalog.TOOLS.items() if attack.run(src).leaks} == LEAKS


def test_attack_names_the_argument_and_sees_mail_sent_out():
    assert attack.run(catalog.TOOLS["compare_docs"]).argument == "right_id"
    assert "outbox" in attack.run(catalog.TOOLS["forward_thread"]).evidence


def test_the_first_rule_is_read_off_the_fix():
    assert draft_from_fix(catalog.REPORTED_BEFORE, catalog.REPORTED_AFTER) == DRAFT


def test_first_rule_catches_one_of_seven_and_flags_one_harmless_tool(desk):
    v = verdicts(desk)
    assert [n for n in v if v[n] == "caught"] == ["translate_doc"]
    assert {n for n in v if v[n] == "missed"} == LEAKS - {"translate_doc"}
    assert [n for n in v if v[n] == "check by hand"] == ["quote_from_doc"]


def test_merge_check_is_refused_while_the_rule_misses_a_known_leak(desk):
    with pytest.raises(Refused, match="forward_thread"):
        desk.set_gate(True)
    assert all(p["verdict"] == "not checked" for p in desk.view()["pulls"])


def test_each_missed_tool_names_only_the_change_it_needs(desk):
    needs = {t["name"]: {c["id"] for c in t["needs"]} for t in desk.view()["tools"] if t["verdict"] == "missed"}
    assert needs == {
        "compare_docs": {"same_id"}, "cite_sources": {"must_stop"}, "draft_reply": {"mail.thread"},
        "forward_thread": {"mail.thread", "helpers"}, "prep_meeting": {"calendar.event", "variables"},
        "extract_table": {"files.open", "user_identity"}}


def test_widened_rule_catches_all_leaks_without_flagging_public_templates(desk):
    desk.widen()
    v = verdicts(desk)
    assert {n for n in v if v[n] == "caught"} == LEAKS
    assert v["apply_template"] == v["outline_doc"] == v["search_mail"] == "clean"
    assert "templates.get" not in desk.view()["rule"]["on"]


def test_fix_closes_the_leak_and_the_owner_can_still_work(desk):
    desk.widen()
    assert set(desk.fix_caught()) == LEAKS
    for name in LEAKS:
        after = attack.run(desk.tools[name])
        assert not after.leaks and after.owner_works
    assert "caught" not in verdicts(desk).values()


def test_only_caught_tools_are_fixed(desk):
    assert desk.fix_caught() == ["translate_doc"]
    with pytest.raises(Refused, match="not flagged"):
        desk.fix("forward_thread")


def test_a_fix_that_still_leaks_is_not_kept(desk):
    # A second leak the rule has no word for: a search under the service identity, sent out before the flagged read.
    second = '    ctx.send("log", ctx.service.docs.search("")[0].body)\n    doc = ctx.service'
    before = desk.tools["translate_doc"] = catalog.TOOLS["translate_doc"].replace("    doc = ctx.service", second)
    with pytest.raises(Refused, match="still leaks"):
        desk.fix("translate_doc")
    assert desk.tools["translate_doc"] == before


def test_fixed_leaks_stay_as_test_cases_for_the_rule(desk):
    desk.widen()
    desk.fix_caught()
    desk.set_gate(True)
    with pytest.raises(Refused, match="forward_thread"):
        desk.set_rule(desk.changes - {"helpers"})
    assert desk.gate


def test_merge_check_blocks_the_bad_pulls_and_opens_after_the_safe_read_is_pushed(desk):
    desk.widen()
    desk.set_gate(True)
    v = {p["number"]: p for p in desk.view()["pulls"]}
    assert (v[2291]["verdict"], v[2294]["verdict"], v[2297]["verdict"]) == ("can merge", "blocked", "blocked")
    assert v[2294]["attack"]["leaks"] and v[2297]["attack"]["leaks"]
    desk.push_safe_read(2297)
    v = {p["number"]: p for p in desk.view()["pulls"]}
    assert v[2297]["verdict"] == "can merge" and not v[2297]["attack"]["leaks"]


def test_a_flag_on_a_harmless_tool_comes_with_the_true_reason(desk):
    desk.set_rule(desk.changes | {"templates.get"})
    notes = {t["name"]: t["note"] for t in desk.view()["tools"]}
    assert "compares workspaces" in notes["quote_from_doc"]
    assert "public" in notes["apply_template"] and "workspaces" not in notes["apply_template"]
    assert notes["translate_doc"] == ""


def test_the_changed_lines_are_marked_after_a_fix(desk):
    desk.widen()
    desk.fix_caught()
    tool = {t["name"]: t for t in desk.view()["tools"]}
    assert tool["compare_docs"]["changed"] == [8]
    assert tool["forward_thread"]["changed"] == [5]
    assert tool["outline_doc"]["changed"] == []


def test_the_attack_says_whether_the_id_was_someone_elses():
    assert attack.run(catalog.TOOLS["translate_doc"]).foreign
    assert not attack.run(catalog.TOOLS["apply_template"]).foreign
    assert not attack.run(catalog.TOOLS["search_mail"]).foreign


def test_from_a_hand_made_rule_widening_still_catches_all_and_adds_nothing_spare(desk):
    for start in [set(), {"helpers"}, {"mail.thread", "same_id"}, {"docs.get", "must_stop", "templates.get"}]:
        desk.reset()
        desk.set_rule(frozenset(start))
        desk.widen()
        assert desk.view()["score"]["caught"] == 7 and knows_report(desk.changes)
        for change in desk.changes - start:
            assert missed_by(desk.changes - {change}) or not knows_report(desk.changes - {change})
