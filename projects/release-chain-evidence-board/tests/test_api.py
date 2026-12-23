import pytest
from fastapi.testclient import TestClient

from chainboard import signing
from chainboard.api import app

client = TestClient(app)
REPO = "restore-orchestrator"


def row(name=REPO, **state):
    rows = client.post("/api/estate", json=state).json()["rows"]
    return next(r for r in rows if r["name"] == name)


def failed(r):
    return {c["id"] for c in r["checks"] if not c["ok"]}


ALL = ["short_lived_token", "signing", "provenance", "dependencies"]


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Release chain evidence board" in client.get("/").text


def test_starting_estate_blocks_and_audit_only_warns():
    enforce = client.post("/api/estate", json={}).json()["totals"]
    audit = client.post("/api/estate", json={"mode": "audit"}).json()["totals"]
    assert enforce == {"ships": 3, "warned": 0, "blocked": 5}
    assert audit == {"ships": 3, "warned": 5, "blocked": 0}


def test_fixes_make_the_release_ship():
    assert failed(row()) == set(ALL)
    fixed = row(fixes={REPO: ALL})
    assert fixed["verdict"] == "ships" and fixed["slsa"] == 2


@pytest.mark.parametrize("tamper,expected", [
    ("swap_image", {"sbom", "signing", "provenance"}),
    ("laptop_signature", {"sbom", "signing", "provenance"}),
    ("edit_sbom", {"sbom"}),
])
def test_tampering_is_caught(tamper, expected):
    r = row(fixes={REPO: ALL}, tamper={REPO: tamper})
    assert failed(r) == expected and r["verdict"] == "blocked"


def test_exception_covers_advisory_until_it_expires():
    def dependencies(days):
        return "dependencies" not in failed(row(exceptions={REPO: {"DEMO-2026-0101": days}}))

    assert dependencies(14) and not dependencies(0)


def test_evidence_signatures_verify_outside_the_app():
    pack = client.post(f"/api/evidence/{REPO}", json={"fixes": {REPO: ALL}}).json()
    statement = signing.open_envelope(pack["attestations"]["provenance"])
    assert statement["subject"][0]["digest"]["sha256"] == pack["image_sha256"]
    assert pack["sbom"]["bomFormat"] == "CycloneDX"
    tampered = {**pack["attestations"]["provenance"], "payload": pack["attestations"]["signature"]["payload"]}
    assert signing.open_envelope(tampered) is None


def test_files_and_unknown_repository():
    assert "validationFailureAction: Audit" in client.get("/api/policy.yaml?mode=audit").text
    assert "cosign sign" in client.get("/api/pipeline/backup-agent").text
    assert "id_tokens" in client.get("/api/pipeline/catalog-indexer").text
    assert client.get("/api/pipeline/nope").status_code == 404
