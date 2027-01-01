"""The hard rule: agreement of agents is not evidence, lines written by different machines are."""

from witnesscheck.check import check
from witnesscheck.models import Finding

ALERT = {"id": "t", "desk": "DESK-1", "dst": "198.51.100.20"}
LINES = {
    "S1": {"EventID": 4624, "Computer": "BK02", "TargetUserName": "svc-backup", "IpAddress": "192.0.2.5"},
    "S2": {"EventID": 4624, "Computer": "FS01", "TargetUserName": "design1", "IpAddress": "192.0.2.5"},
    "P1": {"EventID": 1, "Computer": "DESK-1", "Image": "backup.exe", "ProcessGuid": "g1"},
    "N1": {"id.orig_h": "192.0.2.5", "id.resp_h": "198.51.100.20", "orig_bytes": 42},
}


OTHER_SENDER = {"P2": {"EventID": 3, "Computer": "DESK-1", "ProcessGuid": "g2", "DestinationIp": "198.51.100.20"}}


def finding(agent, says, cites, fields=None, given=()):
    return Finding(agent=agent, says=says, claim="c", subject="s", cites=cites, fields=fields or {}, given=list(given))


def three(says="harmless", signin=("S1",), programs=("P1",), connections=("N1",), given=("programs",)):
    return {
        "signins": finding("signins", says, list(signin)),
        "programs": finding("programs", says, list(programs)),
        "connections": finding("connections", says, list(connections), given=given),
    }


def test_harmless_with_the_receiving_computer_on_record():
    out = check(ALERT, three(), LINES)
    assert out.verdict == "harmless"
    assert out.witnesses == ["BK02", "DESK-1", "SENSOR-1"]


def test_two_agents_on_the_suspects_line_are_one_witness():
    out = check(ALERT, three(signin=("S2",), connections=()), LINES)
    assert out.verdict == "person"
    assert "same line" in out.witness_line and "one witness, not 2" in out.witness_line


def test_three_findings_on_one_line_are_one_witness():
    found = {a: finding(a, "harmless", ["P1"]) for a in ("signins", "programs", "connections")}
    only = check(ALERT, found, LINES, single=True)
    assert only.verdict == "person"
    assert "all 3 rest on 1 line" in only.witness_line and "one witness, not 3" in only.witness_line


def test_no_line_from_the_receiving_end_goes_to_a_person():
    out = check(ALERT, three(signin=("S2",)), LINES)
    assert out.verdict == "person"
    assert "received" in out.missing


def test_a_given_finding_lends_its_lines_so_one_line_can_speak_twice():
    out = check(ALERT, three(signin=("S1",), connections=("N1",)), LINES)
    assert out.traces["connections"] == ["N1", "P1"]


def test_a_finding_that_disagrees_borrows_nothing():
    found = three("break-in")
    found["programs"] = finding("programs", "harmless", ["P1"])
    assert check(ALERT, found, LINES).traces["connections"] == ["N1"]


def test_a_cited_line_that_does_not_exist_is_refused():
    out = check(ALERT, three(signin=("S9",)), LINES)
    assert out.verdict == "person" and "S9" in " ".join(out.refused["signins"])


def test_fields_must_equal_the_line():
    found = three()
    found["connections"] = finding("connections", "harmless", ["N1"], fields={"orig_bytes": "43"})
    out = check(ALERT, found, LINES)
    assert out.verdict == "person" and "orig_bytes" in " ".join(out.refused["connections"])


def test_break_in_needs_two_machines_and_one_that_is_not_the_suspect():
    one = three("harmless")
    one["programs"] = finding("programs", "break-in", ["P1"])
    assert check(ALERT, one, LINES).verdict == "person"
    two = three("break-in", signin=("S2",), programs=("P1",), connections=("N1",))
    assert check(ALERT, two, LINES).verdict == "break-in"


def test_a_contradicting_line_is_named_not_outvoted():
    out = check(ALERT, three(), LINES | OTHER_SENDER)
    assert out.verdict == "person" and "program line 2" in out.missing


def test_an_unanswered_question_is_a_gap_never_a_no():
    found = three()
    del found["programs"]
    out = check(ALERT, found, LINES)
    assert out.verdict == "person" and "what ran" in out.missing


def test_an_agent_may_not_cite_a_line_it_was_not_given():
    out = check(ALERT, three(signin=("P1",)), LINES)
    assert out.verdict == "person" and out.refused["signins"]
