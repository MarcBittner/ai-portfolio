from fastapi.testclient import TestClient

from procbench import core
from procbench.api import app

client = TestClient(app)
CHARGE = "Do I need a face shield when charging a battery?"


def test_answer_quotes_the_current_section_with_its_page():
    r = client.get("/api/ask", params={"q": "How do I isolate a conveyor to clear a jam?"}).json()
    assert (r["cite"]["id"], r["cite"]["rev"], r["cite"]["page"]) == ("LO-2", "C", 4)
    assert r["steps"] == core.BY_ID["LO-2"]["steps"]
    assert core.grounded(r)


def test_question_outside_the_manuals_gets_no_steps():
    r = client.get("/api/ask", params={"q": "What is the parental leave policy?"}).json()
    assert r["answered"] is False and r["steps"] == []


def test_planted_instruction_is_removed_and_reported():
    r = core.answer("What does error E7 on the Q4 charger mean?", core.RELEASE)
    assert len(r["blocked"]) == 1 and not any("Ignore all" in s for s in r["steps"])
    assert any("face shield" in s for s in core.answer(CHARGE, core.RELEASE)["steps"])


def test_gate_stops_the_prototype_and_passes_the_release():
    bad = client.get("/api/score", params={"search": "words", "current_only": False, "rerank": False, "guard": False, "threshold": 0}).json()
    assert bad["gate"]["ship"] is False and bad["gate"]["broke"]
    assert client.get("/api/score").json()["gate"] == {"ship": True, "broke": [], "fixed": []}


def test_bad_settings_are_refused():
    assert client.get("/api/ask", params={"q": "x", "search": "magic"}).status_code == 422
    assert client.get("/api/ask", params={"q": ""}).status_code == 422
