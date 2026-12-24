import json

import pytest

from inforce import answers
from inforce.answers import Case, ask, check_model_answer, redact
from inforce.library import NEXT_NOTICE, build
from inforce.versions import Version


def case(q, program="Vouchers", action="2026-11-02", application=None):
    return Case(question=q, program=program, action_date=action, application_date=application)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_redaction():
    text = ("Ms. Ortega (SSN 123-45-6789, born 04/12/1961, 555-201-3344, r.ortega@mail.test) of 14 Pine Street, "
            "voucher V-0098123, has $48,000 in savings. Can she sign a statement within 60 days?")
    out, found = redact(text)
    for secret in ("Ortega", "6789", "1961", "3344", "mail.test", "Pine", "0098123"):
        assert secret not in out
    assert "$48,000" in out and "60 days" in out
    assert {"name", "SSN", "birth date", "phone", "email", "address", "record number"} == set(found)


def test_amounts_dates_and_sections_survive_redaction():
    text = "Is $1,250,000 over the limit in section 3.4 on 2026-11-02 for the Public housing program?"
    assert redact(text) == (text, [])


def test_rule_in_force_beats_similar_old_text():
    q = "What is the highest amount of net assets a family can certify with a signed statement?"
    early, late = (ask(build([]), case(q, action=d)) for d in ("2026-06-30", "2026-07-01"))
    assert (early["section"], early["source"]) == ("3.4", "Handbook R-100") and "$5,000" in early["quote"]
    assert (late["section"], late["source"]) == ("3.4", "Notice 2026-04") and "$50,000" in late["quote"]


@pytest.mark.parametrize("q", ["Can the agency pay for a new parking garage at headquarters?", "Can tenants keep dogs?",
                               "Can the landlord raise the rent?", "Does the unit need smoke detectors?", "???", "1234"])
def test_not_covered_is_no_answer(q):
    r = ask(build([]), case(q))
    assert r["outcome"] == "not covered" and r["answer"] == ""


def test_search_without_dates_cannot_tell_two_wordings_apart():
    r = ask(build([]), case("Up to what amount of net assets is a signed statement enough?"))
    assert r["source"] == "Notice 2026-04" and r["plain"]["source"] == "Handbook R-100"
    assert r["plain"]["wordings"] == 2 and r["plain"]["gap"] < 0.02


def test_application_date_is_requested():
    q = "What share of income do medical expenses have to pass before they are deducted?"
    assert ask(build([]), case(q, "Public housing", "2026-09-01"))["outcome"] == "needs application date"
    a = ask(build([]), case(q, "Public housing", "2026-09-01", "2026-05-20"))
    b = ask(build([]), case(q, "Public housing", "2026-09-01", "2026-07-20"))
    assert "3 percent" in a["quote"] and "10 percent" in b["quote"]


SENT = [Version.of("3.4", "Assets", "Notice 2026-04", "2026-05-05", "2026-07-01",
                   "The agency may accept a signed statement when net family assets are $50,000 or less. "
                   "The agency verifies assets with documents every three years.")]


@pytest.mark.parametrize("reply, fault", [
    ({"answer": "Up to $50,000.", "quote": "a signed statement when net family assets are $50,000 or less"}, ""),
    ({"answer": "$48,000 is below $50,000.", "quote": "when net family assets are $50,000 or less"}, ""),
    ({"answer": "Documents are needed every 3 years.", "quote": "verifies assets with documents every three years"}, ""),
    ({"answer": "Up to $5,000.", "quote": "a signed statement when net family assets are $50,000 or less"}, "5000"),
    ({"answer": "Within thirty days.", "quote": "a signed statement when net family assets are $50,000 or less"}, "30"),
    ({"answer": "Up to $50,000.", "quote": "a signed statement is fine up to $50,000 in all cases"}, "not in the text"),
    ({"answer": "Up to $50,000.", "quote": "$50,000"}, "too short"),
    ({"answer": "", "quote": "when net family assets are $50,000 or less"}, "empty"),
])
def test_model_answer_is_checked(reply, fault):
    got = check_model_answer({"covered": True, "section": "3.4", **reply}, SENT, "She has $48,000.")
    assert (fault in got) if fault else got == ""


def test_model_citing_a_section_it_was_not_given():
    assert "9.9" in check_model_answer({"covered": True, "section": "9.9", "answer": "x", "quote": "y" * 30}, SENT, "")


Q = "What is the highest amount of net assets a family can certify with a signed statement?"


def test_good_model_answer_is_used_and_sees_only_text_in_force(monkeypatch):
    seen = {}

    def chat(system, prompt):
        seen["prompt"] = prompt
        return json.dumps({"covered": True, "section": "3.4", "answer": "Up to $50,000.",
                           "quote": "net family assets are $50,000 or less"}), "test model"
    r = ask(build([]), case(Q + " Tenant SSN 123-45-6789."), chat)
    assert r["written_by"] == "model" and r["answer"] == "Up to $50,000."
    assert "$5,000" not in seen["prompt"] and "6789" not in seen["prompt"]
    assert r["sent"] == seen["prompt"]


@pytest.mark.parametrize("reply", [
    "not json", "[]", '{"covered": true}', '{"covered":true,"section":3,"answer":[],"quote":null}',
    '{"covered":true,"section":"3.4","answer":"Up to $5,000.","quote":"net family assets are $50,000 or less"}'])
def test_bad_model_answer_falls_back_to_the_quoted_rule(reply):
    r = ask(build([]), case(Q), lambda s, p: (reply, "test model"))
    assert r["written_by"] == "rules" and "$50,000" in r["answer"] and r["model_note"]


def test_model_down(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = ask(build([]), case(Q))
    assert r["written_by"] == "rules" and "did not answer" in r["model_note"]


def test_new_notice_marks_only_the_answers_it_changes():
    old = build([])
    given = [ask(old, case(Q, action="2026-11-02")), ask(old, case(Q, action="2027-01-20")),
             ask(old, case("How long is a voucher valid for the housing search?", action="2027-01-20")),
             ask(old, case("How long must records be kept?", action="2027-01-20"))]
    assert [g["section"] for g in given] == ["3.4", "3.4", "4.1", "7.1"]
    assert "60 days" in given[2]["quote"]
    out = [answers.recheck(build([NEXT_NOTICE]), g) for g in given]
    assert [o["state"] for o in out] == ["Still right", "Out of date", "Out of date", "Still right"]
    assert "$55,000" in out[1]["now_text"] and "120 days" in out[2]["now_text"]
    again = ask(build([NEXT_NOTICE]), case(Q, action="2027-01-20"))
    assert again["source"] == "Notice 2027-01"
    assert answers.recheck(build([NEXT_NOTICE]), again)["state"] == "Still right"


def test_a_refusal_by_the_model_stays_right_until_the_wordings_it_read_change():
    old = build([])
    refused = ask(old, case("How long is the voucher valid?", action="2027-01-20"),
                  lambda s, p: ('{"covered": false}', "test model"))
    assert refused["outcome"] == "not covered" and refused["written_by"] == "model"
    assert answers.recheck(old, refused)["state"] == "Still right"
    after = answers.recheck(build([NEXT_NOTICE]), refused)
    assert after["state"] == "Out of date" and "Ask again" in after["now_text"]


def test_a_notice_that_repeats_the_wording_does_not_make_an_answer_wrong():
    old = build([])
    given = ask(old, case(Q))
    same = NEXT_NOTICE.replace("$55,000", "$50,000").replace("2027-01-01", "2026-10-01")
    assert answers.recheck(build([same]), given)["state"] == "Still right"


@pytest.mark.parametrize("q, program, day, state", [
    ("Up to what amount of net assets is a signed statement enough?", "Vouchers", "2026-11-02", "wrong"),
    ("Up to what amount of net assets is a signed statement enough?", "Vouchers", "2026-06-30", "in force"),
    ("What share of income do medical expenses have to exceed?", "Vouchers", "2026-11-02", "unclear"),
])
def test_text_found_without_dates_is_called_wrong_only_when_that_is_known(q, program, day, state):
    assert ask(build([]), case(q, program, day))["plain"]["state"] == state


def test_a_section_cited_with_its_label_is_accepted():
    reply = json.dumps({"covered": True, "section": "Section 3.4", "answer": "Up to $50,000.",
                        "quote": "net family assets are $50,000 or less"})
    assert ask(build([]), case(Q), lambda s, p: (reply, "test model"))["written_by"] == "model"


@pytest.mark.parametrize("text, secret", [
    ("My client Rosa Alvarez, born 4 May 1961, has savings", "Rosa"), ("born 4 May 1961", "1961"),
    ("tenant: Rosa Alvarez", "Rosa"), ("Head of household Maria Lopez", "Maria"), ("the family of John Smith", "John"),
    ("lives at 14 W Pine St", "Pine")])
def test_common_ways_to_write_personal_data_are_removed(text, secret):
    assert secret not in redact(text)[0]
