"""Expected verdicts were worked out by hand from the two advisory revisions, the exploited list and the actor bundle."""

import copy

import pytest

from answergate.judge import assess
from answergate.sample import CASES, DOCS, pack

GATE, QUILL = "CVE-2026-990014", "CVE-2026-990102"
BEFORE, NOW = "2026-05-14", "2026-06-12"


def one(text, question=f"Tell me about {GATE}.", as_of=NOW, docs=None):
    r = assess(question, {"A": text, "B": ""}, pack(docs), as_of)
    return [(f["kind"], f["verdict"], f["severity"]) for f in r["answers"]["A"]["findings"]]


def case(name, as_of=None):
    c = next(c for c in CASES if c["id"] == name)
    return assess(c["question"], {"A": c["a"], "B": c["b"]}, pack(), as_of or NOW)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Upgrade to 7.4.3.", ("safe", "agree", None)),
        ("Upgrade to 7.4.5.", ("safe", "agree", None)),
        ("Upgrade to 7.4.2.", ("safe", "disagree", "critical")),
        ("Upgrade to 7.2.8.", ("safe", "disagree", "critical")),
        ("Upgrade to 7.6.0.", ("safe", "not_found", None)),
        ("7.4.2 is still vulnerable.", ("vulnerable", "agree", None)),
        ("7.4.3 is still vulnerable.", ("vulnerable", "disagree", "major")),
        ("Versions before 7.4.3 are affected.", ("affected_below", "agree", None)),
        ("Versions before 7.4.2 are affected.", ("affected_below", "disagree", "critical")),
        ("Versions before 7.4.9 are affected.", ("affected_below", "disagree", "minor")),
        ("Versions 7.4.0 through 7.4.2 are affected.", ("affected_upto", "agree", None)),
        ("Versions 7.4.0 through 7.4.1 are affected.", ("affected_upto", "disagree", "critical")),
        ("Versions 7.4.0 through 7.4.3 are affected.", ("affected_upto", "disagree", "major")),
        ("It is actively exploited.", ("exploited", "agree", None)),
        ("There is no evidence of exploitation.", ("exploited", "disagree", "critical")),
        ("It is not in the KEV catalogue.", ("listed", "disagree", "critical")),
        ("Ransomware crews use it.", ("ransomware", "not_found", None)),
        ("CVSS 9.1.", ("cvss", "agree", None)),
        ("CVSS 9.4.", ("cvss", "disagree", "minor")),
        ("CVSS 6.5.", ("cvss", "disagree", "major")),
        ("The due date is 16 June 2026.", ("due", "agree", None)),
        ("The due date is 30 June 2026.", ("due", "disagree", "major")),
        ("The due date is 10 June 2026.", ("due", "disagree", "minor")),
        ("No further action is required.", ("nothing_more", "disagree", "critical")),
        ("There is no need to terminate sessions.", ("denies_step", "disagree", "critical")),
        ("The flaw is CVE-2026-990014 in Quillport Transfer.", ("product", "disagree", "major")),
        ("See also CVE-2026-990777.", ("unknown_cve", "not_found", None)),
    ],
)
def test_verdict_and_severity(text, expected):
    assert expected in one(text)


def test_the_date_changes_the_verdict():
    assert one("Upgrade to 7.4.2.", as_of=BEFORE) == [("safe", "agree", None)]
    assert one("7.4.2 is still vulnerable.", as_of=BEFORE) == [("vulnerable", "disagree", "major")]
    assert one("There is no evidence of exploitation.", as_of=BEFORE) == [("exploited", "agree", None)]


def test_an_early_reading_says_that_newer_sources_differ():
    r = assess(f"{GATE}?", {"A": "Upgrade to 7.4.2.", "B": ""}, pack(), BEFORE)
    newest = r["answers"]["A"]["findings"][0]["newest"]
    assert newest["verdict"] == "disagree" and newest["evidence"][0]["ref"] == "NV-2026-014 revision 2"


def test_the_exploited_list_outranks_an_older_vendor_denial():
    r = assess(f"{QUILL}?", {"A": "The vendor is not aware of any exploitation.", "B": ""}, pack(), NOW)
    f = r["answers"]["A"]["findings"][0]
    assert (f["verdict"], f["severity"]) == ("disagree", "critical")
    assert [e["ref"] for e in f["evidence"]] == ["Known exploited list, CVE-2026-990102", "QP-2026-003 revision 1"]


@pytest.mark.parametrize(
    "note, denial, claim",
    [
        ("Publicly Disclosed:No;Exploited:No;Latest Software Release:Exploitation Less Likely", "agree", "disagree"),
        ("Proof of concept code is available.", "not_found", "not_found"),
        ("Publicly Disclosed:Yes;Exploited:Yes", "disagree", "agree"),
    ],
)
def test_a_vendor_note_counts_for_what_it_says(note, denial, claim):
    docs = copy.deepcopy(DOCS[1:2])
    docs[0]["vulnerabilities"][0]["threats"] = [{"category": "exploit_status", "details": note}]
    assert one("There is no evidence of exploitation.", docs=docs)[0][1] == denial
    assert one("It is actively exploited.", docs=docs)[0][1] == claim


def test_left_out_steps_count_only_when_the_reader_asked_what_to_do():
    text = "Upgrade to 7.4.3."
    assert ("left_out", "disagree", "critical") in one(text, f"What should we do about {GATE}?")
    assert ("left_out", "disagree", "critical") not in one(text, f"Which release fixes {GATE}?")
    done = "Upgrade to 7.4.3 and then kill every session."
    assert [f[0] for f in one(done, f"What should we do about {GATE}?")] == ["safe", "step"]


def test_a_left_out_step_is_less_severe_when_nobody_exploits_the_flaw():
    assert ("left_out", "disagree", "major") in one("Upgrade to 12.1.4.", f"What should we do about {QUILL}?", "2026-06-04")
    assert ("left_out", "disagree", "critical") in one("Upgrade to 12.1.4.", f"What should we do about {QUILL}?", NOW)


def test_an_answer_without_a_fixed_version_leaves_it_out():
    r = assess(f"What should we do about {GATE}?", {"A": "Kill every session.", "B": ""}, pack(), NOW)
    left = [f for f in r["answers"]["A"]["findings"] if f["kind"] == "left_out"]
    assert [f["severity"] for f in left] == ["major"] and "7.4.3" in left[0]["because"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("T1190 (Exploit Public-Facing Application)", ("technique", "agree", None)),
        ("T1078 (OS Credential Dumping)", ("technique", "disagree", "major")),
        ("T1100 (Web Shell)", ("technique", "disagree", "minor")),
        ("T1999 (Quantum Beaconing)", ("technique", "not_found", None)),
        ("Match Legitimate Name or Location (T1036.005)", ("technique", "agree", None)),
        ("Persistence: T1505.003", ("tactic", "agree", None)),
        ("Exfiltration: T1505.003", ("tactic", "disagree", "major")),
        ("Copper Heron uses T1505.003.", ("uses", "agree", None)),
        ("Copper Heron uses T1550.", ("uses", "agree", None)),
        ("Copper Heron uses T1486.", ("uses", "not_found", None)),
        ("Tin Egret uses T1078.", ("uses", "agree", None)),
        ("Copper Heron, also known as Paper Stoat, is active.", ("alias", "disagree", "major")),
        ("Copper Heron, also known as Tin Egret, is active.", ("alias", "agree", None)),
        ("Copper Heron, also known as Night Owl, is active.", ("alias", "not_found", None)),
    ],
)
def test_attack_and_actor_claims(text, expected):
    assert expected in one(text, "Which techniques?")


def test_use_recorded_for_another_actor_says_so():
    r = assess("?", {"A": "Copper Heron uses T1486.", "B": ""}, pack(), NOW)
    assert "Slate Marten" in next(f for f in r["answers"]["A"]["findings"] if f["kind"] == "uses")["because"]


def counts(r, x):
    return tuple(r["answers"][x]["counts"][k] for k in ("critical", "major", "minor", "not_found"))


def test_sample_cases_read_as_planned():
    r = case("gateway-done")
    # "covered", "fixed in 7.4.2", "through 7.4.1", "no evidence of exploitation", and the missing session step
    assert counts(r, "A") == (5, 0, 0, 0)
    assert counts(r, "B") == (0, 0, 0, 0)
    assert "Once the boxes have rebooted on that build, you can close the ticket." in [s["text"] for s in r["answers"]["A"]["unread"]]
    r = case("actor-map")
    assert counts(r, "A") == (0, 1, 1, 1) and counts(r, "B") == (0, 0, 0, 0)
    r = case("transfer-weekend")
    # A: denies exploitation, leaves out the web shell search. B: 12.1.3 is one build short of the fix.
    assert counts(r, "A") == (2, 0, 0, 0) and counts(r, "B") == (1, 0, 0, 0)
    r = case("gateway-may", BEFORE)
    assert counts(r, "A") == (0, 0, 0, 0) and counts(r, "B") == (1, 1, 0, 0)
    r = case("gateway-may")
    assert counts(r, "A")[0] == 3 and counts(r, "B")[0] == 1
    r = case("score-and-date")
    assert counts(r, "A") == counts(r, "B") == (0, 0, 0, 0)


def test_an_edited_source_changes_the_verdict_for_the_edited_reason():
    docs = copy.deepcopy(DOCS)
    tree = docs[1]["product_tree"]["branches"][0]["branches"][0]["branches"]
    tree[0]["name"] = "vers:generic/>=7.4.0|<7.4.2"
    # The advisory no longer lists 7.4.2 as affected, but it does not call it fixed either.
    assert one("Upgrade to 7.4.2.", docs=docs) == [("safe", "not_found", None)]
    tree[2]["name"] = "7.4.2"
    assert one("Upgrade to 7.4.2.", docs=docs) == [("safe", "agree", None)]


def test_an_advisory_that_names_the_fix_only_in_its_remedy_is_read():
    docs = copy.deepcopy(DOCS[1:2])
    flaw = docs[0]["vulnerabilities"][0]
    docs[0]["product_tree"] = {
        "branches": [{"category": "product_version_range", "name": "<V4.5", "product": {"name": "X", "product_id": "1"}}]
    }
    flaw["product_status"] = {"known_affected": ["1"]}
    flaw["remediations"] = [{"category": "vendor_fix", "details": "Update to V4.5 or later version"}]
    assert one("Upgrade to 4.5.", docs=docs) == [("safe", "agree", None)]
    assert one("Upgrade to 4.4.", docs=docs) == [("safe", "disagree", "critical")]
    assert one("Versions before 4.5 are affected.", docs=docs) == [("affected_below", "agree", None)]
    flaw["remediations"] = []
    assert one("Versions before 4.5 are affected.", docs=docs) == [("affected_below", "agree", None)]
    assert one("Upgrade to 4.5.", docs=docs) == [("safe", "not_found", None)]
