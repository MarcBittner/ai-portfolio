import pytest
from fastapi.testclient import TestClient

from chartdesk import api, charts, draft, evaluate, verify
from chartdesk.summarize import VERSIONS, summarize

client = TestClient(api.app)


@pytest.fixture(autouse=True)
def _clean():
    api.ADDED.clear()


def terms(pid, version="v2"):
    return {(c["section"], c["term"]) for c in summarize(pid, version)}


def test_stopped_drug_family_history_and_negation_are_left_out():
    said = terms("p1")
    assert ("medications", "losartan") in said
    assert ("medications", "lisinopril") not in said
    assert ("problems", "breast cancer") not in said
    assert ("problems", "coronary disease") not in said


def test_v2_still_misses_a_drug_quit_by_phone():
    assert ("medications", "atorvastatin") in terms("p3")


def test_every_v2_claim_cites_a_real_line_and_passes_the_check():
    for pid in charts.PATIENTS:
        for c in summarize(pid):
            assert verify.check(pid, c) == [], c


@pytest.mark.parametrize("claim,reason", [
    ({"text": "Taking lisinopril 10 mg daily", "cites": ["L3"], "section": "medications"}, "stopped on 2026-04-22"),
    ({"text": "Metformin 2000 mg", "cites": ["L9"], "section": "medications"}, "number 2000"),
    ({"text": "Takes warfarin", "cites": ["L2"], "section": "medications"}, "not on the cited line"),
    ({"text": "History of breast cancer", "cites": ["L5"]}, "relative"),
    ({"text": "Coronary disease", "cites": ["L14"]}, "does not have"),
    ({"text": "Hypertension", "cites": ["L99"]}, "not in this chart"),
    ({"text": "Hypertension", "cites": []}, "no chart line"),
])
def test_unsupported_claims_are_held_back(claim, reason):
    assert reason in "; ".join(verify.check("p1", claim))


@pytest.mark.parametrize("text,cite", [("No history of coronary disease", "L14"), ("Mother had breast cancer", "L5")])
def test_a_claim_that_says_the_same_as_its_line_passes(text, cite):
    assert verify.check("p1", {"text": text, "cites": [cite]}) == []


def test_model_text_is_parsed_with_its_citations():
    claims = draft.parse("- Type 2 diabetes [L1]\n- Taking lisinopril 10 mg daily [L3].\n- Allergic to penicillin [L4]")
    assert [c["cites"] for c in claims] == [["L1"], ["L3"], ["L4"]]
    assert [bool(verify.check("p1", c)) for c in claims] == [False, True, False]


def test_gate_ships_v2_and_blocks_a_return_to_v1():
    assert evaluate.gate("v2", "v1")["ship"]
    assert not evaluate.gate("v1", "v2")["ship"]
    assert evaluate.score("v2")["found"] == evaluate.score("v2")["needed"]
    assert len(evaluate.score("v1")["wrong"]) > len(evaluate.score("v2")["wrong"])


def test_a_correction_becomes_a_test_case():
    assert client.get("/api/gate").json()["candidate"]["wrong"] == []
    claim = {"patient": "p3", "section": "medications", "term": "atorvastatin"}
    assert client.post("/api/wrong", json=claim).status_code == 200
    assert client.get("/api/gate").json()["candidate"]["wrong"] == [claim]


def test_api_surface():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    for v in VERSIONS:
        assert client.get(f"/api/chart/p1?version={v}").status_code == 200
    assert client.get("/api/chart/zz").status_code == 404
    assert client.post("/api/wrong", json={"patient": "p1", "section": "medications", "term": "x"}).status_code == 422
