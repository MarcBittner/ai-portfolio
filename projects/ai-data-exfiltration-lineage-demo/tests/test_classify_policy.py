from exfil_lineage import policy
from exfil_lineage.classify import classify, luhn, top_level


def test_luhn():
    assert luhn("4111 1111 1111 1111")
    assert not luhn("4111 1111 1111 1112")


def test_labels():
    assert classify("key AKIAIOSFODNN7EXAMPLE") == {"secrets"}
    assert "customer-pii" in classify("a@x.example b@y.example c@z.example")
    assert "customer-pii" in classify("card 4111 1111 1111 1111")
    assert classify("plain sentence about lunch") == set()
    assert "hr-confidential" in classify("EMP-1042 base pay 188000")
    assert "hr-confidential" not in classify("base pay is discussed here")
    assert "source-code" in classify("import os\ndef f():\n    return 1\n")


def test_levels():
    assert top_level({"secrets", "internal-confidential"}) == 4
    assert top_level(set()) == 0


def test_policy_matrix():
    assert policy.decide(0, "unsanctioned_ai") == "allow"
    assert policy.decide(2, "unsanctioned_ai") == "warn"
    assert policy.decide(3, "mcp_external") == "block"
    assert policy.decide(3, "sanctioned_ai") == "allow"
    assert policy.decide(4, "sanctioned_ai") == "warn"


def test_escalation_only_warn_for_elevated():
    assert policy.escalate("warn", "elevated") == "block"
    assert policy.escalate("warn", "normal") == "warn"
    assert policy.escalate("allow", "elevated") == "allow"
