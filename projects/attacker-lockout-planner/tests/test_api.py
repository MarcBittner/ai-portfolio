from fastapi.testclient import TestClient

from lockout import sample
from lockout.main import app

client = TestClient(app)
DOCS = sample.documents()


def test_proposed_plan_goes_through_check():
    plan = client.post("/api/plan", json={"documents": DOCS, "keep": []}).json()["plan"]
    got = client.post("/api/check", json={"documents": DOCS, "plan": plan})
    assert got.json()["locked_out"] and got.headers["cache-control"] == "private, no-store"


def test_bad_input_gets_a_plain_answer():
    for sent, says in (
        ({"documents": DOCS | {"iam": "{,"}}, "IAM export"), ({"documents": DOCS, "plan": ["stop:nothing"]}, "does not fit"),
        ({"documents": {}}, "Cannot use")):
        r = client.post("/api/check", json=sent)
        assert r.status_code == 422 and says in r.json()["detail"]
    assert client.post("/api/plan", json={"documents": DOCS, "keep": ["Nobody"]}).status_code == 422
    assert client.post("/api/check", content=b"x" * 1_500_001).status_code == 413


def test_names_from_the_export_cannot_break_out_of_a_command():
    evil = "ci-deploy; rm -rf $(HOME)"
    docs = {k: v.replace("ci-deploy", evil) for k, v in DOCS.items()}
    steps = client.post("/api/check", json={"documents": docs, "plan": [f"keysoff:{evil}"]}).json()["steps"]
    assert f"--user-name '{evil}' " in steps[0]["commands"][0]


def test_health():
    assert client.get("/health").status_code == 200
