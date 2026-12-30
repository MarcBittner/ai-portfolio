from fastapi.testclient import TestClient

from priorauth import auth
from priorauth.evalset import evaluate
from priorauth.main import app
from priorauth.reader import checks, ground, read_rules

client = TestClient(app)
READY = ("Member ID: RVB-204817\nCPT: 73721\nDx M23.221\nPhysical therapy: 8 weeks.\nX-ray: done 11/02.\n"
         "Exam: McMurray positive.")
TRAP = "Member #: RVB-550912\nCPT: 73721\nDx M25.561\nPain began 9 weeks ago. No physical therapy yet."


def signin(role, token=""):
    token = client.post("/api/signin", json={"role": role, "token": token}).json()["token"]
    return token, {"authorization": "Bearer " + token}


def test_read_then_only_the_nurse_approves():
    token, coordinator = signin("coordinator")
    read = client.post("/api/read", json={"note": READY}, headers=coordinator).json()
    assert read["ready"] and all(f["quote"] in READY for f in read["fields"])
    body = {"note": READY, "seen": read["seen"]}
    assert client.post("/api/approve", json=body).status_code == 401
    assert client.post("/api/approve", json=body, headers=coordinator).status_code == 403
    _, nurse = signin("nurse", token)
    done = client.post("/api/approve", json=body, headers=nurse)
    assert done.status_code == 200 and done.json()["audit"][0]["what"].startswith("approved")
    changed = {"note": READY + " edited", "seen": read["seen"]}
    assert client.post("/api/approve", json=changed, headers=nurse).status_code == 409


def test_an_unmet_criterion_cannot_be_approved():
    _, nurse = signin("nurse")
    read = client.post("/api/read", json={"note": TRAP}, headers=nurse).json()
    assert not read["ready"]
    body = {"note": TRAP, "seen": read["seen"]}
    assert client.post("/api/approve", json=body, headers=nurse).status_code == 409


def test_a_value_that_is_not_in_the_note_is_thrown_out():
    fields = ground({"member_id": "RVB-999999", "therapy_weeks": "12"}, TRAP)
    assert fields["member_id"] == {"value": "", "quote": "", "rejected": "RVB-999999"}
    assert not checks(fields)[3]["met"]


def test_weeks_of_pain_are_not_weeks_of_therapy():
    assert read_rules(TRAP, "v2")["therapy_weeks"]["value"] == ""
    assert read_rules(TRAP, "v3")["therapy_weeks"]["value"] == "9"


def test_gate_and_rollback():
    assert [evaluate(v)["go"] for v in ("v1", "v2", "v3")] == [False, True, False]
    _, nurse = signin("nurse")
    assert client.post("/api/release", json={"version": "v3"}, headers=nurse).status_code == 409
    assert client.post("/api/release", json={"version": "v2"}, headers=nurse).json()["active"] == "v2"
    assert client.post("/api/rollback", headers=nurse).json()["active"] == "v1"


def test_forged_and_expired_tokens_are_refused():
    token, _ = signin("coordinator")
    assert auth.verify(token[:-3] + "AAA") is None
    assert auth.verify(auth.issue("s", "nurse", ttl=-1)) is None


def test_workflow_keeps_judgement_with_a_person():
    steps = client.get("/api/workflow?per_month=600").json()["steps"]
    assert steps[0]["id"] == "read"
    assert next(s for s in steps if s["id"] == "review")["saved"] == 0
    assert client.get("/api/workflow?per_month=0").status_code == 422


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "change desk" in client.get("/").text
    assert client.get("/web/app.js").status_code == 200
