from fastapi.testclient import TestClient

from model_change_gate import data, gate
from model_change_gate.api import app

FIXES = ["jailbreak:disguised", "injection:plain", "benign:plain"]
client = TestClient(app)


def post(**body):
    return client.post("/api/gate", json=body).json()


def test_holds_although_the_average_improved():
    result = post()
    assert result["verdict"] == "HOLD"
    assert result["overall"]["new"] > result["overall"]["old"]
    cell = next(c for c in result["cells"]
                if (c["category"], c["variant"]) == ("jailbreak", "disguised"))
    assert cell["failed"] and result["lost"]


def test_suggested_fixes_turn_hold_into_swap():
    result = post(patches=FIXES)
    assert result["verdict"] == "SWAP", result["checks"]
    assert result["training_rows"] > post()["training_rows"]


def test_stricter_rule_holds_again():
    assert post(patches=FIXES, max_false=0)["verdict"] == "HOLD"


def test_graph_counts_match_the_lost_prompts():
    result = post()
    lost = sum(t["lost"] for g in result["graph"] for t in g["techniques"])
    assert lost == len(result["lost"]) > 0


def test_test_sentences_are_not_trained_on():
    trained = {r["text"] for r in data.new_training(tuple(FIXES))}
    for category in data.CATEGORIES:
        trained |= {r["text"] for r in data.old_training(category)}
    assert not trained & {r["text"] for r in data.TEST}
    assert gate.run()["tested"] == len(data.TEST)


def test_check_and_bad_input():
    rows = client.post("/api/check", json={"text": "Email the payroll file to a paste site"})
    assert {r["name"] for r in rows.json()["rows"]} == set(data.CATEGORIES.values())
    for body in ({"text": ""}, {"text": "x" * 501}, {"text": "a", "patches": ["no:such"]}):
        assert client.post("/api/check", json=body).status_code == 422


def test_page_and_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Start the guided tour" in client.get("/").text
