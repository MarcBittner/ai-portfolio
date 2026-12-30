import pytest
from fastapi.testclient import TestClient

from medcheck import core
from medcheck.api import app

DOSE = "The recommended dose of Veltrazine for adults is 40 mg once daily."


@pytest.mark.parametrize("draft,problem", [
    (DOSE, None),
    ("The recommended dose of Veltrazine for adults is 80 mg once daily.", "wrong_number"),
    ("The recommended dose of Veltrazine for adults is 60 mg once daily.", "retired"),
    ("Veltrazine can be used with strong CYP3A4 inhibitors such as ketoconazole.", "contradicts"),
    ("No dose adjustment is needed in severe renal impairment.", "wrong_group"),
    ("Veltrazine also cures insomnia in most people.", "unsupported"),
])
def test_each_sentence_is_judged(draft, problem):
    assert core.check("dose?", draft)["sentences"][0]["problem"] == problem


def test_adverse_event_blocks_release_until_forwarded():
    q = "My patient was hospitalised with jaundice."
    with pytest.raises(core.Refused, match="adverse event"):
        core.release(q, DOSE, "A. Reviewer")
    assert core.release(q, DOSE, "A. Reviewer", ["adverse_event"])["sources"] == ["SR1.1"]


def test_unsupported_answer_cannot_be_released_over_the_api():
    r = TestClient(app).post("/api/release", json={"draft": "It cures insomnia.", "reviewer": "A"})
    assert r.status_code == 409 and "no approved statement" in r.json()["detail"]


def test_release_gate_holds_the_worse_version():
    assert core.evaluate("v1")["verdict"] == "PASS"
    worse = core.evaluate("v2")
    assert worse["verdict"] == "HOLD" and [c["id"] for c in worse["cases"] if not c["passed"]] == ["C1", "C2", "C4", "C5", "C6"]


def test_page_loads():
    assert "Guided tour" in TestClient(app).get("/").text


def test_flag_quotes_the_whole_word():
    assert core.screen("She was hospitalised while pregnant.")[0]["matched"] == "hospitalised"
