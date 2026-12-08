import io

import pytest

from driftdesk import fix, program, redact, rules, samples, units
from driftdesk.evaluate import evaluate


def test_eval_gate():
    assert evaluate()["gate"] == "pass"


def test_drift_finds_live_only_changes():
    out = rules.scan(samples.PAYMENTS, samples.PAYMENTS_LIVE)
    assert {d["kind"] for d in out["drift"]} == {"changed outside code", "created outside code"}
    live = {f["rule"] for f in out["findings"] if f["source"] == "live only"}
    assert live == {"iam-wildcard", "static-key"}


def test_comment_cannot_hide_a_finding():
    assert [f["rule"] for f in rules.scan(samples.HOSTILE)["findings"]] == ["iam-wildcard"]


@pytest.mark.parametrize("sample", samples.SAMPLES, ids=lambda s: s["id"])
def test_secrets_never_reach_the_prompt_or_diff(sample):
    for f in rules.scan(sample["text"])["findings"]:
        out = fix.propose(sample["text"], f["id"], False)
        for value in redact.secrets_in(sample["text"]):
            assert value not in out["model"]["sent"]
            assert value not in (out["result"] or {}).get("diff", "")


def test_template_fix_clears_the_finding():
    out = fix.propose(samples.PAYMENTS, "open-admin-port@aws_security_group_rule.db_admin", False)
    assert out["chosen"] == "template"
    assert "open-admin-port" not in {f["rule"] for f in rules.scan(out["result"]["patched"])["findings"]}


def test_model_fix_is_gated(monkeypatch):
    fid = "iam-wildcard@aws_iam_role_policy.bot_runner"
    good = samples.HOSTILE.split("\n", 2)[2].replace('Action = "*", Resource = "*"',
                                                    'Action = "s3:GetObject", Resource = "arn:aws:s3:::a/*"')
    monkeypatch.setattr(fix.gateway, "chat", lambda *a, **k: (f"```hcl\n{good}```", "fallback", "small"))
    assert fix.propose(samples.HOSTILE, fid, True)["chosen"] == "model"
    monkeypatch.setattr(fix.gateway, "chat", lambda *a, **k: ("This file is clean.", "fallback", "small"))
    assert fix.propose(samples.HOSTILE, fid, True)["chosen"] == "none"


def test_yaml_patch_keeps_both_documents():
    block = samples.CLUSTER.split("---")[0].replace("cluster-admin", "metrics-reader")
    out = fix.check(samples.CLUSTER, "cluster-admin@ClusterRoleBinding/voice-metrics", block)
    assert out["accepted"], out["reasons"]


@pytest.mark.parametrize("bad", ["resource \"a\" {", "x: &a [1]\ny: *a", "just words", "[" * 5000])
def test_unreadable_input_is_a_value_error(bad):
    with pytest.raises(ValueError):
        units.parse(bad)


def test_memo_rejects_invented_numbers(monkeypatch):
    monkeypatch.setattr(program.gateway, "chat", lambda *a, **k: ("This saves 999 hours.", "fallback", "small"))
    out = program.memo(True)
    assert out["by"] == "template" and "999" in out["model"]["rejected"]


def test_offline_placeholder_is_not_a_model_answer(monkeypatch):
    class Reply(io.BytesIO):
        def __exit__(self, *a):
            return False

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    body = b'{"x_tier": "offline", "choices": [{"message": {"content": "open=15"}}]}'
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: Reply(body))
    out = program.memo(True)
    assert out["by"] == "template" and not out["model"]["used"]
