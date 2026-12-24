import pytest

from letterdesk.draft import problem

SOURCE = "Come on {f1} at {f2}.\nCall {f3} before {f4}."
GOOD = "Venga el {f1} a las {f2}.\nLlame al {f3} antes del {f4}."


def test_a_draft_that_keeps_every_mark_in_its_line_passes():
    assert problem(GOOD, SOURCE) == ""


def test_marks_may_change_their_order_inside_a_line():
    assert problem("A las {f2} del {f1}, venga.\nAntes del {f4} llame al {f3}.", SOURCE) == ""


@pytest.mark.parametrize("draft, fault", [
    (GOOD.replace("{f4}", "marzo"), "left out"),
    (GOOD + " {f3}", "more than once"),
    (GOOD.replace("{f4}", "{f9}"), "not in the letter"),
    # Appointment and deadline changed places: both marks are there, but in the wrong lines.
    (GOOD.replace("{f1}", "{x}").replace("{f4}", "{f1}").replace("{x}", "{f4}"), "another line"),
    (GOOD.replace("Venga", "Venga 2 veces"), "digit"),
    (GOOD.replace("Venga", "Venga ٣ veces"), "digit"),
    (GOOD.replace("\n", " "), "lines"),
    (SOURCE, "not translated"),
    ("", "empty"),
    ("x" * 30_000, "too long"),
])
def test_a_draft_that_touches_the_facts_is_refused(draft, fault):
    assert fault in problem(draft, SOURCE)
