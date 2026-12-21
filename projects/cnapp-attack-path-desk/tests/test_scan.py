from fastapi.testclient import TestClient

from cnappdesk.api import app
from cnappdesk.inventory import sample
from cnappdesk.paths import apply_fix, find_paths, rank_fixes
from cnappdesk.rules import posture_score, scan

client = TestClient(app)


def test_sample_findings_cover_rules():
    rules = {f.rule for f in scan(sample())}
    assert {"S3_PUBLIC", "RDS_PUBLIC", "SG_OPEN_ADMIN", "IAM_ADMIN", "EC2_IMDSV1",
            "ROOT_NO_MFA", "TRAIL_PARTIAL", "S3_UNENCRYPTED"} <= rules


def test_attack_path_through_jump_host_reaches_phi():
    ids = {p["id"] for p in find_paths(sample())}
    assert "i-jump>bucket-phi-exports" in ids
    assert "i-jump>db-imaging" in ids
    assert "internet>bucket-analysis-share" in ids


def test_scoped_role_instance_has_no_phi_path():
    assert not any(p["id"].startswith("i-api>") for p in find_paths(sample()))


def test_least_privilege_fix_breaks_most_paths():
    inv = sample()
    order = rank_fixes(inv, scan(inv), find_paths(inv))
    assert order[0]["paths_broken"] >= 2
    assert order[0]["rule"] in {"IAM_ADMIN", "SG_OPEN_ADMIN"}


def test_fix_closes_path_and_raises_score():
    inv = sample()
    before = posture_score(scan(inv))
    fixed = apply_fix(inv, "IAM_ADMIN", "role-jump")
    assert not any(p["id"].startswith("i-jump>") for p in find_paths(fixed))
    assert posture_score(scan(fixed)) > before


def test_api_scan_and_fixes():
    r = client.post("/api/scan", json={}).json()
    assert r["paths"] and r["fix_order"][0]["paths_broken"] >= 2
    r2 = client.post("/api/scan", json={"fixes": [{"rule": "IAM_ADMIN", "resource": "role-jump"}]}).json()
    assert r2["score"] > r["score"]


def test_api_rejects_malformed_inventory():
    assert client.post("/api/scan", json={"inventory": {"accounts": []}}).status_code == 422


def test_health_and_index():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Attack path" in client.get("/").text
