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


def test_each_bad_draft_caught_by_its_own_check():
    by_id = {c["id"]: c for c in CASES}
    for b in BAD_PROPOSALS:
        failed = {r["id"] for r in domain.results(by_id[b["case"]], b["proposal"]["message"]) if not r["ok"]}
        assert b["check"] in failed, b["id"]


def test_templates_are_plain_language():
    for c in CASES:
        if c["id"] not in domain.ABSTAIN:
            assert domain.grade(domain.template(c)) <= domain.MAX_GRADE


def test_not_approved_is_not_read_as_approved():
    denied = next(c for c in CASES if c["id"] == "denied")
    assert all(r["ok"] for r in domain.results(denied, domain.template(denied)))


def test_reformatted_date_is_rejected():
    case = CASES[0]
    with pytest.raises(Rejected):
        engine.check(case, {"message": domain.template(case).replace("January 8, 2027", "1/8/2027")})
