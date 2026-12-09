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


def test_rules_find_expected_lines():
    got = {c["id"]: sorted((f["rule"], f["line"]) for f in domain.findings(c)) for c in CASES}
    assert got["debounced-collector"] == [("R1", 1), ("R4", 7)]
    assert got["remote-config"] == [("R2", 4), ("R3", 2)]
    assert got["unguarded-battery"] == [("R7", 2)]
    assert got["badge-and-size"] == [("R5", 5), ("R6", 1)]
    assert got["clean-canvas"] == []


def test_nit_only_is_not_blocking():
    assert domain.verdict_of([{"rule": "R4", "line": 1}]) == "approve_with_nits"
    assert domain.verdict_of([]) == "approve"
