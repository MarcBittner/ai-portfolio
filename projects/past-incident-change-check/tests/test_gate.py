import pytest
from conftest import diff

from gate import engine
from gate.engine import Change, gate, run_check

EXPECTED = {
    "no-gaps": ("stopped", "stopped"),
    "tax-per-line": ("ready", "ready"),
    "own-items": ("ready", "stopped"),
    "shipping-back": ("ready", "ready"),
}


@pytest.mark.parametrize("key", EXPECTED)
def test_verdicts_before_and_after_last_weeks_incident(history, key):
    before, after = (gate(history, diff(key), last_week) for last_week in (False, True))
    assert (before["verdict"], after["verdict"]) == EXPECTED[key]
    assert before["ownTests"]["passed"]
    assert len(before["suite"]) == 5 and len(after["suite"]) == 6
    assert len(after["thrownOut"]) == 1


def test_a_stopped_change_names_the_incident_and_the_line(history):
    [found] = gate(history, diff("no-gaps"), False)["stopped"]
    assert found["date"] == "2 September 2025"
    assert found["got"] == "INV-00001, INV-00002, INV-00001"
    assert found["lines"][0]["file"] == "shop/invoices.py"


def test_lines_that_only_work_together_are_named_together(history):
    [found] = gate(history, diff("own-items"), True)["stopped"]
    assert {block["file"] for block in found["lines"]} == {"shop/refunds.py", "shop/orders.py"}
    assert any("in items.items()" in line for block in found["lines"] for line in block["added"])
    assert (found["expected"], found["got"]) == ("$27.98 paid back over three returns", "$27.99 paid back")


def test_looking_for_the_line_leaves_the_change_as_it_was(history):
    change = Change(history, diff("own-items"))
    try:
        assert change.culprits("one_at_a_time")
        assert run_check(change.tree, "one_at_a_time")["status"] == "failed"
    finally:
        change.close()


BREAKS = """diff --git a/shop/refunds.py b/shop/refunds.py
--- a/shop/refunds.py
+++ b/shop/refunds.py
@@ -1,4 +1,5 @@
 from dataclasses import dataclass
+{line}
 
 from .money import share
 
"""


def test_a_change_that_breaks_the_program_is_stopped_not_passed(history):
    result = gate(history, BREAKS.format(line="raise RuntimeError('broken')"), False)
    assert result["verdict"] == "stopped"
    assert not result["ownTests"]["passed"]
    assert any(found["got"] == "RuntimeError: broken" for found in result["stopped"])


def test_a_change_that_never_ends_is_cut_off_and_the_next_run_works(history, monkeypatch):
    monkeypatch.setattr(engine, "TIME_LIMIT", 1)
    change = Change(history, BREAKS.format(line="while True: pass"))
    try:
        assert run_check(change.tree, "shipping_once")["got"] == "no answer after 1 seconds"
    finally:
        change.close()
    assert run_check(history.head, "shipping_once")["status"] == "passed"
