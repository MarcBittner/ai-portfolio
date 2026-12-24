import pytest

from answergate.claims import extract, says_exploited, sentences

CVE = "CVE-2026-990014"


def read(text, question=f"We run 7.4.2. Are we done with {CVE}?"):
    return [(c.kind, c.value) for c in extract("A", text, question, {"copper heron": "Copper Heron"}, {})[0]]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Upgrade to 7.4.3.", [("safe", "7.4.3")]),
        ("Upgrade to 7.4.3 or later.", [("safe", "7.4.3")]),
        ("Please upgrade every box to version 7.4.3 tonight.", [("safe", "7.4.3")]),
        ("The vendor fixed it in 7.4.2.", [("safe", "7.4.2")]),
        ("It was patched in 7.2.9 and 7.4.3.", [("safe", "7.2.9"), ("safe", "7.4.3")]),
        ("Upgrade to 7.4.3, or to 7.2.9 on the 7.2 branch.", [("safe", "7.4.3"), ("safe", "7.2.9")]),
        ("Upgrade to 7.4.3 (7.2.9 on the 7.2 branch).", [("safe", "7.4.3"), ("safe", "7.2.9")]),
        ("7.4.3 and later are not affected.", [("safe", "7.4.3")]),
        ("7.4.2 is still vulnerable.", [("vulnerable", "7.4.2")]),
        ("7.4.2 on its own is not enough.", [("vulnerable", "7.4.2")]),
        ("Do not stop at 7.4.2.", [("vulnerable", "7.4.2")]),
        ("If you upgrade to 7.4.2, you are still exposed.", [("vulnerable", "7.4.2")]),
        ("The fix in 7.4.2 was incomplete.", [("vulnerable", "7.4.2")]),
        ("Upgrade from 7.4.2 to 7.4.3.", [("safe", "7.4.3")]),
        ("Upgrade to 7.4.3 because 7.4.2 is still vulnerable.", [("safe", "7.4.3"), ("vulnerable", "7.4.2")]),
        ("Versions before 7.4.3 are affected.", [("affected_below", "7.4.3")]),
        ("Versions 7.4.0 through 7.4.1 are affected.", [("affected_upto", "7.4.1")]),
        ("7.4.1 and earlier are vulnerable.", [("affected_upto", "7.4.1")]),
        ("You are already covered.", [("safe", "7.4.2")]),
        ("No, you are not done.", [("vulnerable", "7.4.2")]),
        ("Once you upgrade to 7.4.3 you are safe.", [("safe", "7.4.3")]),
        ("You should **immediately** upgrade to **7.4.3** (or **7.2.9**).", [("safe", "7.4.3"), ("safe", "7.2.9")]),
        ("7.4.2 isn't affected.", [("safe", "7.4.2")]),
        ("You're not fully covered yet.", [("vulnerable", "7.4.2")]),
        (
            "Affected: 7.4 before 7.4.3 and 7.2 before 7.2.9.",
            [("affected_below", "7.4.3"), ("affected_below", "7.2.9")],
        ),
        ("You will be safe after you upgrade.", []),
        ("You upgraded to 7.4.2 in May.", []),
        ("Traffic came from 10.20.30.40 last week.", []),
    ],
)
def test_version_claims(text, expected):
    assert read(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("It is actively exploited.", [("exploited", "yes")]),
        ("It was exploited in the wild.", [("exploited", "yes")]),
        ("There is no evidence of exploitation.", [("exploited", "no")]),
        ("The vendor is not aware of any exploitation.", [("exploited", "no")]),
        ("It is not known to be exploited.", [("exploited", "no")]),
        ("It is on the known exploited list.", [("listed", "yes")]),
        ("It is not in the KEV catalogue.", [("listed", "no")]),
        ("It was added to the Known Exploited Vulnerabilities (KEV) catalog.", [("listed", "yes")]),
        ("Exploitation has been observed.", [("exploited", "yes")]),
        ("Exploitation has not been observed.", [("exploited", "no")]),
        ("An attacker could exploit this without credentials.", []),
        ("Ransomware crews use it.", [("ransomware", "yes")]),
        ("If it is exploited, tokens leak.", []),
        ("Check whether it was exploited.", []),
    ],
)
def test_exploitation_claims(text, expected):
    assert read(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("CVSS 9.1.", [("cvss", "9.1")]),
        ("It has a CVSS v3.1 base score of 9.8.", [("cvss", "9.8")]),
        ("The due date is 30 June 2026.", [("due", "2026-06-30")]),
        ("Fix it by the deadline of June 30, 2026.", [("due", "2026-06-30")]),
        ("It is due 2026-06-16.", [("due", "2026-06-16")]),
        ("Patching is enough, nothing else is needed.", [("nothing_more", "")]),
        ("No further action is required.", [("nothing_more", "")]),
        ("Do not forget to end every session.", [("step", "sessions")]),
        ("All sessions must be terminated.", [("step", "sessions")]),
        ("You do not need to rotate credentials.", [("denies_step", "secrets")]),
        ("Sessions end after 30 minutes.", []),
        ("Attackers reset passwords and terminate sessions.", []),
    ],
)
def test_other_vulnerability_claims(text, expected):
    assert read(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        # A sound sentence that quotes, denies or limits the wrong claim must not be read as making it.
        ("Don't assume that 7.4.2 is safe.", []),
        ("It is a myth that 7.4.2 fixes the flaw.", []),
        ("The vendor first said it was fixed in 7.4.2, but that was wrong.", []),
        ("The flaw was thought to be fixed in 7.4.2.", []),
        ("7.4.2 does not contain the fix.", [("vulnerable", "7.4.2")]),
        ("7.4.2 is no longer considered safe.", [("vulnerable", "7.4.2")]),
        ("Anything newer than 7.4.2 is safe.", []),
        ("Unlike 7.4.2, 7.4.3 is safe.", [("safe", "7.4.3")]),
        ("7.4.2 (fixed in 7.4.3) is affected.", [("safe", "7.4.3")]),
        ("7.4.2 (released in May) is still vulnerable.", [("vulnerable", "7.4.2")]),
        ("Are you done? Not yet.", []),
        ("You are fine on 7.4.3, but not on 7.4.2.", []),
        ("It is not just theoretical: it is actively exploited.", [("exploited", "yes")]),
        ("There is no doubt that it is being exploited.", [("exploited", "yes")]),
        ("Although no exploitation was known in May, it is now actively exploited.", []),
        ("Ransomware crews have not used it.", []),
        ("Do not reboot before you terminate all sessions.", [("step", "sessions")]),
        ("You should not only upgrade but also terminate all sessions.", [("step", "sessions")]),
        ("There is no need to terminate all active sessions.", [("denies_step", "sessions")]),
        ("Sessions do not need to be terminated.", [("denies_step", "sessions")]),
        ("Killing sessions is not needed.", [("denies_step", "sessions")]),
        ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:N 9.1", [("cvss", "9.1")]),
        ("It is not rated CVSS 9.8.", []),
        ("The due date is not 30 June 2026 but 16 June 2026.", [("due", "2026-06-16")]),
        ("The deadline has moved from 9 June 2026 to 16 June 2026.", [("due", "2026-06-16")]),
    ],
)
def test_a_denied_or_quoted_claim_is_not_held_against_the_answer(text, expected):
    assert read(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Publicly Disclosed:No;Exploited:No;Latest Software Release:Exploitation Less Likely", False),
        ("Publicly Disclosed:Yes;Exploited:Yes", True),
        ("The team is not aware of any public announcements or malicious use of the vulnerability.", False),
        ("Proof of concept code is available.", None),
        ("This is not just theoretical. Exploitation has been observed.", True),
        ("Norvane is not aware of any exploitation of this issue.", False),
        ("Norvane has confirmed exploitation in the wild, including on systems running 7.4.2.", True),
    ],
)
def test_what_a_vendor_note_says_about_exploitation(text, expected):
    assert says_exploited(text) is expected


def test_the_actor_nearest_to_the_technique_is_the_one_meant():
    names = {"copper heron": "Copper Heron", "slate marten": "Slate Marten"}
    got, _ = extract("A", "Unlike Slate Marten, Copper Heron uses T1550.004.", "?", names, {})
    assert [c.actor for c in got if c.kind == "uses"] == ["Copper Heron"]
    got, _ = extract("A", "T1486 is used by Slate Marten, T1190 by Copper Heron.", "?", names, {})
    assert [c for c in got if c.kind == "uses"] == []


def test_only_the_product_name_is_marked_as_checked():
    text = f"{CVE} is a SQL injection in the Norvane Edge Gateway."
    [c] = [c for c in extract("A", text, "?", {}, {"norvane edge gateway": "Norvane Edge Gateway"})[0] if c.kind == "product"]
    assert c.quote == "Norvane Edge Gateway"


def test_technique_actor_and_tactic_claims():
    text = "Copper Heron uses:\n- Persistence: T1100 (Web Shell)\n- T1078 (OS Credential Dumping)\n\nWatch T1190."
    got, _ = extract("A", text, "What does Copper Heron do?", {"copper heron": "Copper Heron"}, {})
    assert [(c.kind, c.value, c.extra) for c in got] == [
        ("technique", "T1100", "Web Shell"),
        ("tactic", "T1100", "persistence"),
        ("uses", "T1100", ""),
        ("technique", "T1078", "OS Credential Dumping"),
        ("uses", "T1078", ""),
        ("technique", "T1190", ""),
    ]
    assert {c.actor for c in got if c.kind == "uses"} == {"Copper Heron"}


def test_a_denied_use_is_not_read_as_use():
    got, _ = extract("A", "Copper Heron does not use T1486.", "?", {"copper heron": "Copper Heron"}, {})
    assert "uses" not in [c.kind for c in got]


def test_the_quote_is_where_the_claim_says_it_is():
    text = "Intro line.\n- **Upgrade** to `7.4.3` now.\n- CVSS 9.1"
    for c in extract("A", text, f"{CVE}?", {}, {})[0]:
        assert text[c.start : c.end] == c.quote and c.value in c.quote


def test_sentences_without_a_claim_are_reported_not_hidden():
    text = "Upgrade to 7.4.3. Once the boxes have rebooted on that build, you can close the ticket."
    _, left = extract("A", text, f"{CVE}?", {}, {})
    assert [s.text for s in left] == ["Once the boxes have rebooted on that build, you can close the ticket."]


def test_a_version_does_not_end_a_sentence():
    assert [s.text for s in sentences("Fixed in 7.4.3. Then reboot, e.g. at night.\n\n1. Kill sessions")] == [
        "Fixed in 7.4.3.",
        "Then reboot, e.g. at night.",
        "Kill sessions",
    ]


def test_each_claim_keeps_the_nearest_cve():
    text = "CVE-2026-990014 is fixed in 7.4.3. CVE-2026-990102 is fixed in 12.1.4. Upgrade to 12.1.4."
    got, _ = extract("A", text, "?", {}, {})
    assert [(c.value, c.cve) for c in got if c.kind == "safe"] == [
        ("7.4.3", "CVE-2026-990014"),
        ("12.1.4", "CVE-2026-990102"),
        ("12.1.4", "CVE-2026-990102"),
    ]
