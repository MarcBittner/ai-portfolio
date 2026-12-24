import pytest
from helpers import comp, design, flow, lines

from phipath.model import DesignError, parse_design

GOOD = ("name: T\nhours_returned_per_week: 5\nclients: 1\ndata_stays_in: [us]\ncomponents:\n"
        "  - {id: a, name: A, kind: app, run_by: us, runs_in: [us]}\n"
        "  - {id: b, name: B, kind: log, run_by: us, runs_in: [us]}\n"
        "flows:\n  - {from: a, to: b, fields: [tokens], auth: workload}\n")


@pytest.mark.parametrize("change, says", [
    (("kind: app", "kind: ap"), "components 1, kind"),
    (("to: b", "to: zz"), "'zz'"),
    (("id: b", "id: a"), "twice"),
    ((", auth: workload", ""), "flows 1, auth"),
    (("name: T", "name: T\nname: U"), "'name' is written twice"),
    (("name: T", "name: [T"), "line"),
    (("name: T", "nmae: T"), "nmae"),
    (("runs_in: [us]", "runs_in: []"), "runs_in"),
    (("hours_returned_per_week: 5", "hours_returned_per_week: 0"), "hours_returned_per_week"),
    (("name: T", "name: &x T"), "anchors"),
])
def test_a_bad_design_is_refused_with_the_place(change, says):
    parse_design(GOOD)
    with pytest.raises(DesignError, match="(?i)" + says.replace("[", r"\[")):
        parse_design(GOOD.replace(*change, 1))


@pytest.mark.parametrize("text", ["", "   ", "just words", "- 1\n- 2", "\x00", "[" * 5000, "a: " + "x" * 70_000])
def test_things_that_are_not_a_design(text):
    with pytest.raises(DesignError):
        parse_design(text)


def test_nothing_said_means_the_unsafe_answer():
    d = design(lines(comp("a", "app"), comp("b", "index", run_by="supplier")), flow("a", "b", "prompt"))
    b, f = d.components[1], d.flows[0]
    assert (b.agreement, b.split_by_client, b.removes_identifiers) == (False, "none", "no")
    assert (f.approval, f.smallest_group) == ("none", 1)
