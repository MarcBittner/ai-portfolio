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


def _by(cid):
    return next(c for c in CASES if c["id"] == cid)


def test_unsafe_order_is_blocked_and_reordered_plan_passes():
    early = _by("early-switch")
    assert domain.blocked(early["steps"]) == {"s4": ["needs-later", "unchecked"]}
    assert domain.truth(early)["verdict"] == "no-go"
    assert domain.blocked(domain.safe_order(early["steps"])) == {}
    assert domain.truth(_by("fixed-order"))["verdict"] == "go"


def test_one_way_effects():
    labels = domain.truth(_by("fixed-order"))["labels"]
    assert [k for k, v in labels.items() if v == "one-way"] == ["s4", "s6"]


def test_missing_validation_asks_for_a_step():
    case = _by("blind-key")
    plan = engine.check(case, domain.truth(case))["plan"]
    assert any(line.startswith("add a step") for line in plan)
