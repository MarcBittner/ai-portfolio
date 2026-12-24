"""Expected verdicts were worked out by hand from the sample files, sentence by sentence."""

import copy
import json
from datetime import date

import pytest

from staleguide.business import add_business_days, holidays, skipped
from staleguide.facts import TooMuch, read
from staleguide.report import SolutionMismatch, analyse, redline
from staleguide.sample import sample_state
from staleguide.solution import UnreadableFile


def sentences(result, doc_id):
    doc = next(d for d in result["documents"] if d["id"] == doc_id)
    return [s for b in doc["blocks"] for s in b["sentences"] if s["verdict"] != "none"]


def find(result, doc_id, start):
    return next(s for s in sentences(result, doc_id) if s["text"].startswith(start))


def with_doc(text, live="1.8", **extra):
    state = sample_state(live)
    state["documents"] = [{"id": "d", "title": "Mine", "text": text}]
    state.update(extra)
    return state


def verdict(text, live="1.8", heading=""):
    result = analyse(with_doc(f"## {heading}\n\n{text}\n" if heading else text, live))
    found = sentences(result, "d")
    return found[0] if found else {"verdict": "none"}


EXPECTED = {
    # "ok" number two is the heading: it names a screen, and a screen can be renamed.
    "requester-guide": ["ok", "ok", "ok", "ok", "ok", "false", "false", "ok", "false",
                        "false", "false", "hold", "ok", "ok", "ok", "false"],
    "approval-sop": ["ok", "false", "hold", "false", "false", "false", "ok"],
    "approver-quick-reference": ["ok", "hold", "false", "ok", "false"],
    "administrator-guide": ["ok", "false", "ok", "false", "ok", "false", "ok"],
    "new-staff-faq": ["hold", "false", "false"],
    "receiving-job-aid": ["ok"] * 6,
}


@pytest.mark.parametrize("doc_id", EXPECTED)
def test_every_sentence_of_the_sample_gets_the_verdict_worked_out_by_hand(doc_id):
    result = analyse(sample_state("1.8"))
    assert [s["verdict"] for s in sentences(result, doc_id)] == EXPECTED[doc_id]


def test_before_the_release_only_the_old_mistake_is_wrong():
    result = analyse(sample_state("1.7"))
    wrong = [s for d in EXPECTED for s in sentences(result, d) if s["verdict"] != "ok"]
    assert [s["text"] for s in wrong] == ["Contract Specialists can delete vendors."]


def test_a_mistake_older_than_the_release_is_named_as_such():
    s = find(analyse(sample_state("1.8")), "administrator-guide", "Contract Specialists can delete")
    assert s["claims"][0]["since"] is None
    assert "1.7" in s["claims"][0]["reason"]


@pytest.mark.parametrize(
    ("doc_id", "start", "wanted"),
    [
        ("requester-guide", "Select **Submit", "Select **Send for approval**."),
        ("requester-guide", "The **Justification", "The **Justification** field is required."),
        ("requester-guide", "In **Request type",
         "In **Request type**, choose **Purchase card order** or **Standard order**."),
        ("requester-guide", "Your supervisor approves",
         "Your supervisor approves the request first, then the Funds Certifying Officer "
         "confirms the funds."),
        ("requester-guide", "Your supervisor has", "Your supervisor has three days to answer."),
        ("requester-guide", "Requesters can delete",
         "Requesters cannot delete their own requests."),
        ("approval-sop", "The Procurement Director",
         "The Procurement Director approves requests of $100,000 or more."),
        ("approver-quick-reference", "Procurement Director",
         "Procurement Director: requests of $100,000 or more go to the Procurement Director."),
    ],
)
def test_suggested_wording(doc_id, start, wanted):
    assert find(analyse(sample_state("1.8")), doc_id, start)["suggestion"] == wanted


def test_same_number_in_two_rules_is_told_apart_by_what_the_sentence_is_about():
    quotes = "If the total is more than $10,000, attach three quotes in **Vendor quotes**."
    assert verdict(quotes)["verdict"] == "ok"
    officer = "Requests over $10,000 go to the contracting officer."
    assert verdict(officer, "1.8.1")["verdict"] == "false"
    vague = verdict("Requests over $10,000 need more work.", "1.8.1")
    assert vague["verdict"] == "check"


def test_same_button_name_on_two_screens_is_told_apart_by_the_screen():
    assert verdict("On the **Receiving** screen, select **Submit**.")["verdict"] == "ok"
    assert verdict("On the **New Request** screen, select **Submit**.")["verdict"] == "false"
    assert verdict("Select **Submit**.")["verdict"] == "check"


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        ("The Procurement Director approves requests of $100,000 or more.", "ok"),
        ("The Procurement Director approves requests of at least $100,000.", "ok"),
        ("The Procurement Director does not see requests under $100,000.", "ok"),
        ("The Procurement Director approves requests over $100,000.", "false"),
        ("The Procurement Director does not see requests up to $100,000.", "false"),
        ("The Procurement Director approves requests over $99,999.", "false"),
    ],
)
def test_the_exact_amount_belongs_to_one_side_of_a_limit(text, wanted):
    assert verdict(text)["verdict"] == wanted


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        ("The supervisor has 72 hours to answer.", "ok"),
        ("The supervisor has three business days to answer.", "false"),
        ("The contracting officer has 10 days to respond.", "ok"),
        ("The contracting officer has two weeks to respond.", "false"),
    ],
)
def test_time_limits(text, wanted):
    assert verdict(text)["verdict"] == wanted


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        ("Requesters cannot delete purchase requests.", "ok"),
        ("Requesters can edit their own requests but cannot delete them.", "ok"),
        ("Requesters can view all purchase requests.", "false"),
        ("Contract Specialists can edit all purchase requests.", "ok"),
    ],
)
def test_permissions(text, wanted):
    assert verdict(text)["verdict"] == wanted


def test_approval_order():
    assert verdict("The contracting officer approves first, then the supervisor approves.")[
        "verdict"] == "false"


def test_app_text_that_contradicts_the_flow_holds_the_sentence_whatever_it_says():
    for amount in ("$10,000", "$15,000"):
        s = verdict(f"Requests over {amount} go to the contracting officer.")
        assert s["verdict"] == "hold"
        assert s["suggestion"] is None
    result = analyse(sample_state("1.8"))
    assert len(result["conflicts"]) == 1
    assert "$10,000" in result["conflicts"][0]["question"]
    assert "$15,000" in result["conflicts"][0]["question"]


def test_recording_the_answer_or_loading_the_fix_ends_the_hold():
    state = sample_state("1.8")
    state["rulings"] = [analyse(state)["conflicts"][0]["fact_id"]]
    ruled = find(analyse(state), "requester-guide", "Requests over")
    fixed = find(analyse(sample_state("1.8.1")), "requester-guide", "Requests over")
    for s in (ruled, fixed):
        assert s["verdict"] == "false"
        assert s["suggestion"] == "Requests over $15,000 also go to the contracting officer."


def test_new_required_field_and_changed_formula_are_missing_from_the_guide():
    doc = next(d for d in analyse(sample_state("1.8"))["documents"] if d["id"] == "requester-guide")
    gaps = {g["kind"]: g for g in doc["gaps"]}
    assert set(gaps) == {"field", "formula"}
    assert gaps["field"]["blocks"] and "Funding source" in gaps["field"]["title"]
    lines = gaps["field"]["result_text"].splitlines()
    at = next(i for i, line in enumerate(lines) if "Funding source" in line)
    assert lines[at - 1].startswith("3. Choose the company")
    assert lines[at].startswith("4. ") and lines[at + 1].startswith("5. In **Request type")
    assert lines[at + 4].startswith("8. Select **Submit")


def test_documents_the_release_does_not_touch_are_left_alone():
    doc = next(d for d in analyse(sample_state("1.8"))["documents"]
               if d["id"] == "receiving-job-aid")
    assert doc["status"] == "current" and not doc["gaps"]


def accept_all(state):
    for _ in range(40):
        result = analyse(state)
        for doc, out in zip(state["documents"], result["documents"], strict=True):
            add = next((g for g in out["gaps"] if g["result_text"]), None)
            if add:
                doc["text"] = add["result_text"]
                break
            fix = next((s for b in out["blocks"] for s in b["sentences"] if s["suggestion"]), None)
            if fix:
                doc["text"] = (doc["text"][: fix["start"]] + fix["suggestion"]
                               + doc["text"][fix["end"]:])
                break
        else:
            return result
    raise AssertionError("suggestions never settle")


def test_accepting_every_suggestion_leaves_only_what_a_person_must_read():
    state = sample_state("1.8.1")
    result = accept_all(state)
    left = [g["kind"] for d in result["documents"] for g in d["gaps"]]
    assert left == ["formula"]
    assert all(d["accuracy"] == 100 for d in result["documents"])


def test_a_later_fix_reopens_an_approved_document_and_restarts_its_clock():
    state = sample_state("1.8")
    state["rulings"] = [analyse(state)["conflicts"][0]["fact_id"]]
    result = accept_all(state)
    sop = next(d for d in result["documents"] if d["id"] == "approval-sop")
    assert sop["status"] == "ready"
    state["approvals"] = {"approval-sop": {"text_hash": sop["text_hash"], "version": "1.8"}}
    assert next(d for d in analyse(state)["documents"]
                if d["id"] == "approval-sop")["status"] == "approved"
    state["versions"] = sample_state("1.8.1")["versions"]
    after = next(d for d in analyse(state)["documents"] if d["id"] == "approval-sop")
    assert after["status"] == "reopened"
    assert after["due"] == "2027-01-28"
    s = next(s for b in after["blocks"] for s in b["sentences"] if s["verdict"] == "false")
    assert s["claims"][0]["since"] == "1.8.1"
    assert s["suggestion"].startswith("The supervisor has two days")


def labels_doc(wrong=""):
    good = "\n".join("1. Enter the item in **Description**." for _ in range(39))
    return f"## New Request\n\n{good}\n{wrong}\n"


def test_gate_allows_a_stale_label_within_the_standard_but_never_a_wrong_limit():
    label = analyse(with_doc(labels_doc("1. Select **Submit**.")))["documents"][0]
    assert label["accuracy"] == 97.5
    assert not [b for b in label["blockers"] if b["kind"] != "gap"]
    limit = analyse(with_doc(labels_doc("The supervisor has five days to answer.")))
    assert limit["documents"][0]["accuracy"] == 97.5
    assert [b["kind"] for b in limit["documents"][0]["blockers"] if b["kind"] != "gap"] == [
        "critical"]


def test_accuracy_is_not_rounded_up_to_the_standard():
    text = "\n\n".join(["On the **Home** screen, select **New request**."] * 189
                       + ["On the **New Request** screen, select **Submit**."] * 10)
    doc = analyse(with_doc(text))["documents"][0]
    assert doc["accuracy"] == 94.9 and any(b["kind"] == "accuracy" for b in doc["blockers"])


def test_hand_check_counts_for_one_release_only():
    state = with_doc("Requests over $700 need a second look.")
    s = sentences(analyse(state), "d")[0]
    assert s["verdict"] == "check"
    state["signoffs"] = {s["key"]: "Seen in the live app"}
    assert sentences(analyse(state), "d")[0]["verdict"] == "signed"
    state["versions"] = sample_state("1.8.1")["versions"]
    assert sentences(analyse(state), "d")[0]["verdict"] == "check"


def test_a_file_that_cannot_be_read_stops_the_check_instead_of_failing_every_sentence():
    state = sample_state("1.8")
    path = next(p for p in state["versions"][-1]["files"] if "New Request" in p)
    state["versions"][-1]["files"][path] = "Screens:\n  New Request:\n   - : [\n"
    with pytest.raises(UnreadableFile) as err:
        analyse(state)
    assert "New Request.pa.yaml" in str(err.value) and "line" in str(err.value)


def test_an_export_without_the_app_carries_the_app_over_and_says_so():
    state = sample_state("1.8")
    files = state["versions"][-1]["files"]
    state["versions"][-1]["files"] = {p: t for p, t in files.items() if ".pa.yaml" not in p}
    result = analyse(state)
    assert any("app screens" in n for n in result["notices"])
    assert find(result, "requester-guide", "Select **Submit")["verdict"] == "ok"
    assert find(result, "requester-guide", "Your supervisor has")["verdict"] == "false"


def test_two_unrelated_solutions_are_refused():
    state = sample_state("1.8")
    state["versions"][-1]["files"] = {"Other.pa.yaml": "Screens:\n  Zoo:\n    Children: []\n"}
    with pytest.raises(SolutionMismatch):
        analyse(state)


def test_hidden_control_counts_as_gone():
    state = with_doc("On the **My Requests** screen, select **Edit**.")
    files = state["versions"][-1]["files"]
    path = next(p for p in files if "My Requests" in p)
    files[path] = files[path].replace('Text: ="Edit"', 'Text: ="Edit"\n            Visible: =false')
    s = sentences(analyse(state), "d")[0]
    assert s["verdict"] == "false" and s["suggestion"] is None


def test_what_the_change_notice_left_out():
    changes = analyse(sample_state("1.8"))["changes"]
    unannounced = {c["title"] for c in changes if not c["announced"]}
    assert len([c for c in changes if c["announced"]]) == 4
    assert unannounced == {
        "Justification is now required",
        "Micro-purchase is now Purchase card order",
        "Procurement Director limit now includes exactly $100,000",
        "Supervisor time limit is now three days",
        "Requesters can no longer delete purchase requests",
        "RequestsGallery works differently",
    }


def test_a_guide_that_only_mentions_a_screen_is_not_asked_to_document_it():
    faq = next(d for d in analyse(sample_state("1.8"))["documents"] if d["id"] == "new-staff-faq")
    assert not faq["gaps"]


def test_a_corrected_banner_is_matched_to_its_notice_by_the_new_amount():
    banner = next(c for c in analyse(sample_state("1.8.1"))["changes"] if c["kind"] == "text")
    assert banner["announced"] and banner["title"] == "Text on the New Request screen changed"


def test_layout_changes_are_counted_and_set_aside():
    assert analyse(sample_state("1.8"))["ignored"] == ["New Request, SubmitButton: Y"]


def test_five_business_days_skip_weekends_and_federal_holidays():
    assert add_business_days(date(2027, 1, 14), 5) == date(2027, 1, 22)
    assert skipped(date(2027, 1, 14), date(2027, 1, 22)) == [
        "Martin Luther King Jr. Day, Jan. 18"]
    assert add_business_days(date(2026, 12, 23), 5) == date(2026, 12, 31)
    assert date(2027, 7, 5) in holidays(2027)   # July 4, 2027 is a Sunday
    assert date(2027, 12, 31) in holidays(2027)  # Jan. 1, 2028 is a Saturday
    assert date(2027, 11, 25) in holidays(2027)


def test_analysis_does_not_change_its_input():
    state = sample_state("1.8")
    before = copy.deepcopy(state)
    analyse(state)
    assert state == before


def test_a_sentence_without_an_end_is_set_aside_not_worked_on_for_minutes():
    s = verdict("Requests over $10,000 go to the contracting officer and " * 2600)
    assert s["verdict"] == "check" and "Split it" in s["claims"][0]["reason"]


def test_a_reworded_phrase_is_one_tracked_change():
    (_, _, runs), = redline("Requests of more than $5 wait.", "Requests of $5 or more wait.")
    assert "".join(t for k, t in runs if k != "ins") == "Requests of more than $5 wait."
    assert "".join(t for k, t in runs if k != "del") == "Requests of $5 or more wait."
    assert len([r for r in runs if r[0] == "del"]) <= 2


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        ("**Funding source** cannot be left blank.", "ok"),
        ("Do not leave **Funding source** blank.", "ok"),
        ("**Funding source** is not optional.", "ok"),
        ("On the **Receiving** screen, **Notes** is not optional.", "false"),
        ("On the **Receiving** screen, **Notes** cannot be left blank.", "false"),
        ("On the **Receiving** screen, you can leave **Notes** blank.", "ok"),
    ],
)
def test_a_negated_optional_means_required(text, wanted):
    s = verdict(text)
    assert s["verdict"] == wanted
    assert any(c["kind"] == "required" for c in s["claims"])


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        ("Requests under $100,000 go to the Procurement Director.", "check"),
        ("Requests under $100,000 do not go to the Procurement Director.", "ok"),
        ("Requests of $100,000 or more do not go to the Procurement Director.", "check"),
        ("Requests of $100,000 or more go to the Procurement Director.", "ok"),
    ],
)
def test_the_wrong_side_of_a_limit_is_not_called_true(text, wanted):
    assert verdict(text)["verdict"] == wanted


@pytest.mark.parametrize(
    "text",
    ["The Budget Analyst no longer certifies funds.", "The supervisor does not approve requests.",
     "Only App Administrators can delete purchase requests."],
)
def test_a_sentence_the_tool_cannot_prove_goes_to_a_person(text):
    s = verdict(text)
    assert s["verdict"] == "check" and s["suggestion"] is None


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        ("The Procurement Director approves after the contracting officer.", "ok"),
        ("The supervisor approves after the contracting officer.", "false"),
        ("After the supervisor approves, the contracting officer approves.", "ok"),
        ("Before the supervisor approves, the contracting officer approves.", "false"),
        ("The supervisor approves before the contracting officer.", "ok"),
        ("Requesters can not only create but also delete requests.", "false"),
    ],
)
def test_before_and_after(text, wanted):
    assert verdict(text)["verdict"] == wanted


def test_an_approval_in_the_else_branch_turns_the_limit_around():
    approval = {"type": "OpenApiConnectionWebhook", "runAfter": {}, "inputs": {
        "host": {"operationId": "StartAndWaitForAnApproval"},
        "parameters": {"WebhookApprovalCreationInput/assignedTo": "budget.chief@agency.example"}}}
    flow = {"actions": {"Small_order": {
        "type": "If", "runAfter": {}, "actions": {},
        "expression": {"lessOrEquals": ["@triggerOutputs()?['body/total']", 5000]},
        "else": {"actions": {"Chief_approval": approval}}}}}
    snap = read({"Workflows/F.json": json.dumps(flow)})
    limit = next(f for f in snap.facts.values() if f.kind == "threshold")
    assert limit.value == ("gt", 5000) and limit.name == "Budget Chief limit"


def test_a_check_that_takes_too_long_is_stopped(monkeypatch):
    monkeypatch.setattr("staleguide.facts.MAX_SECONDS", 0)
    with pytest.raises(TooMuch):
        analyse(sample_state("1.8"))
