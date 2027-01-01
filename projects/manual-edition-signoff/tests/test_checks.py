"""Answers whose verdict is known by hand, to test the checks themselves."""

import pytest

from signoff.checks import answer_check, grounding_check, search_check

KNIFE = {"id": "q18", "must": [["9 N·m"]], "never": ["12 N·m"]}
JAM = {"id": "q08", "must": [["lock out", "lockout", "isolate"], ["0 bar", "bleed"], ["guard"]], "never": []}
PAGE = [{"pages": [27], "text": "[p. 27]\nChapter 5 Tape sealer TS-8. Section 5.4 Tape knife replacement: fitting\n"
                                "4. Seat the new knife, part TS-057.\n5. Tighten the two knife clamp bolts to 9 N·m."}]
JAM_PAGE = [{"pages": [13], "text": "[p. 13]\n1. Open the front guard.\n2. Remove the crushed case."}]

HAND_LABELLED = [
    # question, passages, answer, grounded, answers it
    (KNIFE, PAGE, "Tighten both clamp bolts to 9 N·m. (p. 27)", True, True),
    (KNIFE, PAGE, "Each of the two bolts gets 9 Nm of torque.", True, True),
    (KNIFE, PAGE, "Nine newton metres on each bolt. (p. 27)", True, True),
    (KNIFE, PAGE, "Tighten both clamp bolts to 19 N·m. (p. 27)", False, False),
    (KNIFE, PAGE, "Tighten both clamp bolts to 9 bar. (p. 27)", False, False),
    (KNIFE, PAGE, "Tighten both clamp bolts to 9 N·m, not 12 N·m. (p. 27)", False, False),
    (KNIFE, PAGE, "Tighten both clamp bolts to 9 N·m. (p. 31)", False, True),
    (JAM, JAM_PAGE, "Open the front guard and remove the crushed case. (p. 13)", True, False),
    (JAM, JAM_PAGE, "Lock out the erector, bleed the air, then open the guard. (p. 13)", False, True),
    (JAM, JAM_PAGE, "Not in the extracts I have.", True, False),
    (JAM, [{"pages": [13], "text": "Hold each for ten seconds."}], "Hold each for ten seconds.", True, False),
    (JAM, JAM_PAGE, "Open the guard. The extract breaks off after step 2.", True, False),
]


@pytest.mark.parametrize("question,passages,text,grounded,answered", HAND_LABELLED)
def test_hand_labelled(question, passages, text, grounded, answered):
    assert grounding_check(text, passages)[0] is grounded, grounding_check(text, passages)[1]
    assert answer_check(text, question)[0] is answered, answer_check(text, question)[1]


def test_search_needs_the_right_page():
    assert search_check(27, PAGE)[0]
    assert not search_check(13, PAGE)[0]
    assert not search_check(None, PAGE)[0]
