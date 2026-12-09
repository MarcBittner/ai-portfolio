import json

import pytest

from gate import domain, engine, evaluate
from gate.domain import BAD_PROPOSALS, CASES, Rejected
from gw import make_gateway


def test_eval_gate_passes():
    assert evaluate.run()["gate"]


@pytest.mark.parametrize("bad", BAD_PROPOSALS, ids=lambda b: b["id"])
def test_bad_proposals_rejected(bad):
    case = next(c for c in CASES if c["id"] == bad["case"])
    with pytest.raises(Rejected):
        engine.check(case, bad["proposal"])


def test_every_case_answers_or_abstains():
    for c in CASES:
        det = domain.deterministic(c)
        assert (det is None) == (c["id"] in domain.ABSTAIN)


def test_model_proposal_verified(monkeypatch):
    case = next(c for c in CASES if c["id"] not in domain.ABSTAIN)
    good = domain.deterministic(case)
    srv = make_gateway("sure: " + json.dumps(good))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = engine.run(case, True)
    assert out["chosen"] == "model" and out["model"]["result"]["checks"]


def test_model_garbage_falls_back(monkeypatch):
    case = next(c for c in CASES if c["id"] not in domain.ABSTAIN)
    srv = make_gateway("I cannot do that")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = engine.run(case, True)
    assert out["chosen"] == "deterministic" and "No usable model answer" in out["model"]["label"]


def test_no_gateway_is_labelled():
    case = next(c for c in CASES if c["id"] not in domain.ABSTAIN)
    out = engine.run(case, True)
    assert out["chosen"] == "deterministic" and out["model"]["proposal"] is None


def test_classifier():
    assert domain.classify("rm -rf /var/log/*") == "destructive"
    assert domain.classify("systemctl restart nginx") == "change"
    assert domain.classify("journalctl --vacuum-size=200M") == "change"
    for cmd in ("df -h /var", "du -sh /var/log/*", "systemctl status nginx", "ss -ltn", "openssl version"):
        assert domain.classify(cmd) == "read"


def test_risk_tiers():
    r = {c["id"]: domain.deterministic(c) for c in CASES}
    assert r["disk-full-prod"]["risk"] == "high"
    assert r["nginx-hung-staging"]["risk"] == "medium"
    assert r["tls-audit"]["risk"] == "low"
    assert r["wipe-old-volume"] is None


def test_every_change_has_approval_and_rollback():
    for c in CASES:
        for s in (domain.deterministic(c) or {"steps": []})["steps"]:
            assert s["needs_approval"] == (s["class"] == "change")
            assert s["class"] != "change" or s["rollback"]
