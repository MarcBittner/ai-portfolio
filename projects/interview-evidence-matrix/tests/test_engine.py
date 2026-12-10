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


def test_every_citation_is_a_verbatim_candidate_line():
    for c in CASES:
        for r in (domain.truth(c) or []):
            if r["line"]:
                line = next(x for x in c["turns"] if x["id"] == r["line"])
                assert line["who"] == "cand" and r["quote"] == line["text"]


def test_guided_matrix():
    got = {r["skill"]: r["rating"] for r in domain.truth(CASES[0])}
    assert got == {"python": "demonstrated", "evals": "demonstrated", "retrieval": "claimed", "sql": "not discussed", "product": "demonstrated"}


def test_off_limits_question_is_coached():
    case = next(c for c in CASES if c["id"] == "off-limits-question")
    assert "off-limits" in domain.coaching(case)[0]
