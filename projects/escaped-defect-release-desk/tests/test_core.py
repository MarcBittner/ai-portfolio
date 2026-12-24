from releasedesk import gate, llm, signals
from releasedesk.data import SIGNALS


def test_redaction_removes_contact_details():
    text = " ".join(signals.redact(s[5]) for s in SIGNALS)
    assert "@" not in text and "555" not in text


def test_grouping_matches_labels():
    score = signals.accuracy(signals.cluster())
    assert score["precision"] == 100 and 70 <= score["recall"] < 100


def test_severity_one_is_first_and_overdue():
    top = signals.all_clusters()[0]
    assert top["severity"] == 1 and top["component"] == "desktop-agent" and top["overdue"]


def test_hold_until_the_escaped_defect_has_a_test():
    first = gate.plan("2026.12.3", 60, [])
    assert first["decision"] == "HOLD"
    open_ids = [c["id"] for c in signals.all_clusters() if c["severity"] <= 2 and c["component"] == "android-app"]
    extra = [{"id": "RG-" + i, "component": "android-app", "title": "t", "minutes": 4, "critical": False, "flaky": False, "tags": "", "cluster": i} for i in open_ids]
    assert gate.plan("2026.12.3", 60, extra)["decision"] == "GO"


def test_small_budget_cuts_a_critical_path():
    result = gate.plan("2026.12.3", 10, [])
    assert result["minutes"] <= 10 and not result["criteria"][1]["pass"]


def test_draft_with_an_invented_number_is_rejected():
    prompt = "push notification for exposure alert missing on Android 15"
    reply = "TITLE: push alert missing\nGIVEN: Android 15 phone\nWHEN: an exposure alert is sent\nTHEN: the push notification arrives in 30 seconds"
    assert llm.check(reply, prompt)[0] is None
    assert llm.check(reply.replace(" in 30 seconds", ""), prompt)[0]


def test_draft_whose_then_is_the_defect_is_rejected():
    prompt = "push notification for exposure alert missing"
    reply = "TITLE: push alert\nGIVEN: a phone\nWHEN: an exposure alert is sent\nTHEN: the push notification is missing"
    assert llm.check(reply, prompt) == (None, "THEN describes the failure, not the behaviour expected")


def test_stub_is_valid_python():
    stub = llm.pytest_stub("RG-1", {"title": 'He said "x"', "given": '"""', "when": "a\\", "then": "b"})
    compile("import pytest\n" + stub, "stub", "exec")
