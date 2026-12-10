from fastapi.testclient import TestClient

from airgap import bundle, checks, diagnose, evaluate, llm
from airgap.api import app

client = TestClient(app)


def test_eval_gate_passes():
    assert evaluate.run()["passed"]


def test_signature_rejects_any_change():
    signed = bundle.build("2.5.1")
    assert bundle.verify(signed["manifest"], signed["signature"])
    signed["manifest"]["external_urls"].append("https://example.org")
    assert not bundle.verify(signed["manifest"], signed["signature"])
    assert not bundle.verify(bundle.build("2.5.1")["manifest"], "not-hex")


def test_upgrade_path_names_the_intermediate_hop():
    found = checks.run(bundle.build("2.5"), {"distro": "eks", "k8s_minor": 29, "idp": "okta", "current_release": "2.3"})
    path = next(f for f in found if f.code == "UPGRADE_PATH")
    assert "2.3 to 2.4 to 2.5" in path.evidence


def test_matrix_comes_from_the_checks():
    good, bad = checks.matrix("2.5.1"), checks.matrix("2.5")
    assert good["supported"] == good["total"] == 16
    assert bad["supported"] == 0


def test_nothing_is_diagnosed_without_a_reviewer():
    r = client.post("/api/diagnose", json={"text": diagnose.SAMPLE_LOG})
    assert r.status_code == 409
    r = client.post("/api/diagnose", json={"text": diagnose.SAMPLE_LOG, "reviewed_by": "A. Reviewer"})
    assert {c["code"] for c in r.json()["causes"]} == {"IMAGE_PULL", "SCC_DENIED"}
    assert "hunter2" not in r.text and "eyJhbGci" not in r.text


def test_invented_number_is_rejected():
    assert not llm.grounded("There are 99 problems.", "Release 2.5. 9 checks.")
    assert not llm.grounded("Release 2.5.9 failed.", "Release 2.5. 9 checks.")
    assert llm.grounded("Release 2.5 failed 9 checks.", "Release 2.5. 9 checks.")


def test_pages_and_errors():
    assert client.get("/health").json()["status"] == "ok"
    assert "Air-gap release readiness" in client.get("/").text
    assert client.post("/api/review", json={}).json()["ship"] is False
    assert client.post("/api/review", json={"case": "same-site-fixed"}).json()["ship"] is True
    assert client.post("/api/review", json={"case": "nope"}).status_code == 404
    assert client.get("/api/matrix/9.9").status_code == 404
