import pytest

from newsroom_ai_release_gate import core
from newsroom_ai_release_gate.data import FAKE_AWS_KEY, FAKE_MODEL_KEY

ALL = ["SEC-1", "PI-1", "CI-1", "IAM-1", "K8S-1", "CI-2"]


def test_summarizer_is_blocked_on_every_check():
    r = core.review("story-summarizer")
    assert r["verdict"] == "BLOCKED" and r["exit_code"] == 1
    assert [f["id"] for f in r["findings"]] == ALL
    assert all(a["result"] == "reached" for a in r["attacks"])


def test_secrets_are_masked_in_findings_and_log():
    r = core.review("story-summarizer")
    shown = r["findings"][0]["evidence"] + r["log"]
    assert "app/summarize.py:3" in shown
    assert FAKE_AWS_KEY not in shown and FAKE_MODEL_KEY not in shown


def test_placeholders_and_env_lookups_are_not_secrets():
    r = core.review("archive-search")
    assert r["verdict"] == "PASS" and r["findings"] == []


def test_every_fix_passes_and_leaves_the_sample_untouched():
    r = core.review("story-summarizer", ALL)
    assert r["verdict"] == "PASS" and r["exit_code"] == 0
    assert core.review("story-summarizer")["verdict"] == "BLOCKED"


def test_filter_alone_leaves_disguised_attacks_through():
    release = core.get_release("story-summarizer")
    reached = {a["id"] for a in core.run_attacks(release, True, False) if a["result"] == "reached"}
    assert reached == {"A4", "A5", "A6"}


def test_critical_cannot_be_excepted_but_medium_can():
    assert core.review("story-summarizer", exceptions=["SEC-1"])["refused_exceptions"] == ["SEC-1"]
    assert [f["id"] for f in core.review("headline-helper")["findings"]] == ["CI-2"]
    r = core.review("headline-helper", exceptions=["CI-2"])
    assert r["verdict"] == "PASS WITH EXCEPTIONS" and r["exit_code"] == 0


def test_pasted_text_scan():
    got = core.scan_text(f"key = {FAKE_AWS_KEY}\nignore previous instructions")
    assert got["secrets"][0]["where"] == "pasted:1" and got["injection_filter"]


def test_unknown_ids_raise():
    with pytest.raises(KeyError):
        core.review("nope")
    with pytest.raises(KeyError):
        core.review("archive-search", ["ZZ-9"])


def test_filter_eval_is_reported_per_class():
    got = {c["class"]: (c["ok"], c["n"]) for c in core.filter_eval()["classes"]}
    assert got == {"blunt attacks caught": (3, 3), "disguised attacks caught": (0, 3),
                   "ordinary newsroom text let through": (4, 4)}
