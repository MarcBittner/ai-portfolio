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
    assert t["clean-stub"]["monthly_income"] == 6250.01 and t["clean-stub"]["flags"] == []
    assert t["ocr-digit-disagree"]["gross_period"] is None and t["ocr-digit-disagree"]["monthly_income"] is None
    assert t["ytd-mismatch"]["flags"] == ["ytd-mismatch"] and t["ytd-mismatch"]["monthly_income"] is None
    assert t["semimonthly"]["monthly_income"] == 6250.0


def test_a_disagreeing_read_is_never_a_number():
    case = next(c for c in CASES if c["id"] == "ocr-digit-disagree")
    assert domain.truth(case)["gross_period"] is None
