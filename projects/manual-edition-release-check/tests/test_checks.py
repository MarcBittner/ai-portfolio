"""Ten answers whose verdict is known by hand, against the three checks."""

import pytest

from editioncheck.checks import check

PAGES = [{"page": 13, "text": "Check weekly for rubber dust. Tighten the pulley clamp bolt to 28 Nm with a "
                              "calibrated torque wrench."}]
TORQUE = {"page": 13, "must": [["28 Nm"]], "must_not": ["24 Nm"]}
JAM_PAGES = [{"page": 11, "text": "Lock out the sealer at the main isolator before you reach into the tape head. "
                                  "Pull the wrapped tape off the rollers by hand. Let 60 mm hang."}]
JAM = {"page": 11, "must": [["lock out", "lock off", "lockout", "isolate"], ["by hand"]], "must_not": []}


def verdict(answer, expect=TORQUE, pages=PAGES, question="What torque?"):
    r = check(question, answer, pages, expect)
    return r["search"]["ok"], r["grounding"]["ok"], r["answer"]["ok"]


@pytest.mark.parametrize("answer, expected", [
    ("Tighten the clamp bolt to 28 Nm.", (True, True, True)),
    ("Use a calibrated wrench and torque it to twenty-eight... no: 28 newton metres.", (True, True, True)),
    ("The value is 28 N·m.", (True, True, True)),
    ("Tighten the clamp bolt to 82 Nm.", (True, False, False)),  # looks right, is wrong
    ("Tighten the clamp bolt to 2.8 Nm.", (True, False, False)),
    ("Tighten the clamp bolt to 24 Nm.", (True, False, False)),  # last edition's value
    ("Tighten it firmly.", (True, True, False)),
])
def test_torque_answers(answer, expected):
    assert verdict(answer) == expected


@pytest.mark.parametrize("answer, expected", [
    ("First isolate the sealer at the main switch, then pull the tape off by hand.", (True, True, True)),
    ("Pull the tape off the rollers by hand.", (True, True, False)),  # warning missing
    ("Lock out the sealer. Never with a knife: pull the tape off by hand after 5 minutes.", (True, False, True)),
])
def test_jam_answers(answer, expected):
    assert verdict(answer, JAM, JAM_PAGES, "How do I clear a jam?") == expected


def test_search_fails_when_the_right_page_was_not_found():
    assert verdict("28 Nm.", pages=JAM_PAGES)[0] is False


def test_a_missing_part_code_is_not_grounded():
    assert verdict("Use TB-48. The torque is 28 Nm.")[1] is False
