from fastapi.testclient import TestClient

from review_gate.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["ok"] is True
    assert "review gate" in c.get("/").text.lower()


def test_queue_review_and_404():
    assert len(c.get("/api/queue").json()["changes"]) == 8
    r = c.post("/api/changes/C-03/review", json={}).json()
    assert r["verdict"] == "SEND_BACK" and r["note_source"].startswith("offline")
    assert c.post("/api/changes/C-99/review", json={}).status_code == 404


def test_paste_review_and_bad_input():
    d = "--- a/x.py\n+++ b/x.py\n@@ -1,1 +1,2 @@\n+import subprocess\n+subprocess.run(cmd, shell=True)\n"
    r = c.post("/api/review", json={"diff": d}).json()
    assert [f["rule"] for f in r["findings"]] == ["SEC-SHELL"] and r["findings"][0]["line"] == 2
    assert c.post("/api/review", json={"diff": "hello"}).status_code == 422


def test_conventions_and_eval():
    assert {x["id"] for x in c.get("/api/conventions").json()} >= {"SEC-SQL", "TST-REMOVED"}
    assert c.get("/api/eval").json()["gate_passes"]
