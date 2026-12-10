import pytest

from promotion_check import note, rules, scenarios

S = scenarios.build()


def result(key):
    return rules.compare(S[key]["staging"], S[key]["restricted"])


def found(key):
    return {(f["component"], f["setting"], f["rule"]) for f in result(key)["findings"]}


def test_first_deploy_finds_each_planted_problem():
    assert found("first-deploy") == {
        ("database-operator", "role_arn", "partition"),
        ("backups", "storage_endpoint", "fips-endpoint"),
        ("prometheus", "remote_write_url", "egress"),
        ("logging", "log_retention_days", "log-retention"),
        ("secrets", "root_token", "plain-secret"),
        ("messaging", "image", "registry"),
    }


def test_hotfix_finds_hand_edits():
    assert found("night-hotfix") == {
        ("database-operator", "image", "untested-version"),
        ("database-operator", "replicas", "drift"),
        ("logging", "tls_verify", "tls"),
        ("prometheus", "alertmanager_url", "missing"),
    }
    assert result("night-hotfix")["review"] == 1


def test_clean_release_is_ready_with_expected_differences():
    r = result("clean")
    assert r["verdict"] == "READY" and not r["findings"] and r["expected"]


@pytest.mark.parametrize("key", list(S))
def test_applying_fixes_clears_every_required_change(key):
    fixed = rules.apply_fixes(S[key]["staging"], S[key]["restricted"])
    after = rules.compare(S[key]["staging"], fixed)
    assert after["must"] == 0
    assert after["review"] == result(key)["review"]


def test_missing_component_is_found_and_fixed():
    staging = S["clean"]["staging"]
    gov = {k: v for k, v in S["clean"]["restricted"].items() if k != "messaging"}
    assert rules.compare(staging, gov)["findings"][0]["rule"] == "missing"
    assert rules.compare(staging, rules.apply_fixes(staging, gov))["verdict"] == "READY"


def test_secret_value_is_never_returned():
    assert "demo-not-a-real-token" not in str(result("first-deploy"))


@pytest.mark.parametrize("bad", [{}, {"a": 1}, {"a": {"b": []}}, {"a": {"tls_min_version": "x"}}])
def test_bad_config_is_refused(bad):
    with pytest.raises(rules.ConfigError):
        rules.compare(bad, bad)


def test_note_must_cite_real_findings():
    r = result("night-hotfix")
    assert note.check("[F1] [F2] [F3] [F4]", r)
    assert not note.check("Only the TLS setting [F4].", r)
    assert not note.check("Fix it.", r)
    assert not note.check("[F1] [F2] [F3] [F4] [F99]", r)


def test_note_falls_back_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = note.write(result("first-deploy"))
    assert n["source"] == "template" and "[F1]" in n["text"]


def test_made_up_model_citation_is_rejected(monkeypatch):
    monkeypatch.setattr(note.llm, "chat", lambda *a, **k: ("See [F42].", "free", "free"))
    assert note.write(result("first-deploy"))["source"] == "template"
