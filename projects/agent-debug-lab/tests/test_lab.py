from fastapi.testclient import TestClient

from agent_lab.agent import config, evaluate
from agent_lab.api import app
from agent_lab.data import GOOD, LABS

c = TestClient(app)


def test_every_lab_starts_broken_and_can_be_solved():
    for lab in LABS:
        assert not evaluate(config(lab))["solved"], lab
        assert evaluate(config(lab, GOOD))["solved"], lab


def test_run_grades_the_change():
    before = c.post("/api/run", json={"lab": "wrong-tool"}).json()
    after = c.post("/api/run", json={"lab": "wrong-tool", "settings": {"router": "schema"}}).json()
    assert before["layers"]["tool"]["passed"] < before["layers"]["tool"]["total"]
    assert after["solved"]


def test_wrong_input_names_the_field():
    assert "lab" in c.post("/api/run", json={"lab": "x"}).json()["detail"]
    bad = c.post("/api/run", json={"lab": "confident", "settings": {"top_k": "99"}})
    assert bad.status_code == 422 and "top_k" in bad.json()["detail"]
    assert c.get("/health").json() == {"status": "ok"}
    assert "debugging lab" in c.get("/").text
