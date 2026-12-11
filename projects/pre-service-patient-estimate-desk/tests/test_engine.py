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


def test_truth_numbers():
    t = {c["id"]: domain.truth(c) for c in CASES}
    assert t["active-ppo"]["plan_pays_pct"] == {"office_visit": 100, "imaging": 80, "lab": 90}
    assert (t["active-ppo"]["deductible_remaining"], t["active-ppo"]["oop_remaining"]) == (400.0, 2350.0)
    assert t["inverted-percent"]["plan_pays_pct"]["imaging"] == 70
    assert t["terminated"]["coverage"] == "inactive" and t["terminated"]["needs_call"]
    assert t["remaining-missing"]["oop_remaining"] is None and t["remaining-missing"]["needs_call"]


def test_estimate_applies_deductible_then_coinsurance():
    assert domain.estimate(domain.truth(CASES[0])) == 560.0


def test_estimate_capped_by_remaining_out_of_pocket():
    assert domain.estimate(domain.truth(CASES[1])) == 250.0
