from fleet_controls import evals, redact
from fleet_controls.samples import CARD, SHA, fake_aws_key, fake_github


def test_secrets_are_replaced_and_typed():
    out, found = redact.redact(f"key {fake_aws_key()} and {fake_github()}")
    assert fake_aws_key() not in out and fake_github() not in out
    assert {d.type for d in found} == {"AWS_ACCESS_KEY", "GITHUB_TOKEN"}


def test_decoys_survive():
    text = f"commit {SHA} 4242 4242 4242 4241 api_key = os.environ[\"K\"]"
    out, found = redact.redact(text)
    assert out == text and not found


def test_luhn_valid_card_is_redacted():
    assert "[REDACTED:CREDIT_CREDIT" not in redact.redact(CARD)[0]
    assert redact.redact(CARD)[0] == "[REDACTED:CREDIT_CARD]"


def test_assignment_keeps_key_name():
    out, _ = redact.redact("password: hunter2hunter2")
    assert out == "password: [REDACTED:SECRET_ASSIGNMENT]"


def test_labelled_eval_is_perfect_and_nonempty():
    r = evals.redaction_eval()
    assert r["secrets"] >= 10 and r["decoys"] >= 8
    assert r["precision"] == 1.0 and r["recall"] == 1.0 and not r["failures"]


def test_eval_would_catch_a_miss(monkeypatch):
    monkeypatch.setattr(redact, "_PATTERNS", [p for p in redact._PATTERNS if p[0] != "AWS_ACCESS_KEY"])
    assert evals.redaction_eval()["recall"] < 1.0
