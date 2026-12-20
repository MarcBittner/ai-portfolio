import pytest
from fastapi.testclient import TestClient

from scoped_access.api import app, auth, rs
from scoped_access.world import TOKEN_EXCHANGE


@pytest.fixture(autouse=True)
def fresh():
    auth.reset()
    rs.reset()
    return TestClient(app)


c = TestClient(app)


def cc(client, secret, scope):
    return c.post("/oauth/token", data={"grant_type": "client_credentials", "client_id": client,
                                        "client_secret": secret, "scope": scope})


def call(method, path, token=None):
    h = {"authorization": f"Bearer {token}"} if token else {}
    return c.request(method, path, headers=h)


def delegated(user, scope, client="deploy-agent", secret="deploy-demo-secret"):
    idt = c.post("/oidc/login", json={"user": user}).json()["id_token"]
    return c.post("/oauth/token", data={"grant_type": TOKEN_EXCHANGE, "client_id": client,
                                        "client_secret": secret, "scope": scope, "subject_token": idt})


def test_scoped_token_allows_only_its_scope():
    t = cc("deploy-agent", "deploy-demo-secret", "logs:read").json()["access_token"]
    assert call("GET", "/api/logs/checkout", t).status_code == 200
    r = call("POST", "/api/deploy/staging/checkout", t)
    assert r.status_code == 403 and "insufficient-scope" in r.json()["reason"]


def test_resource_rule_denies_service_outside_agent_set():
    t = cc("deploy-agent", "deploy-demo-secret", "logs:read").json()["access_token"]
    assert "resource-denied" in call("GET", "/api/logs/billing", t).json()["reason"]


def test_region_rule_on_customers():
    t = cc("support-agent", "support-demo-secret", "customers:read").json()["access_token"]
    assert call("GET", "/api/customers/c-101", t).status_code == 200
    assert call("GET", "/api/customers/c-102", t).status_code == 403


def test_agent_cannot_request_scope_outside_its_registration():
    r = cc("backup-svc", "backup-demo-secret", "deploy:staging")
    assert r.status_code == 400 and r.json()["error"] == "invalid_scope"


def test_prod_scope_needs_a_human_not_client_credentials():
    r = cc("deploy-agent", "deploy-demo-secret", "deploy:prod")
    assert r.status_code == 403 and "needs a human" in r.json()["error_description"]


def test_token_exchange_carries_actor_and_user_entitlements():
    ok = delegated("sam", "deploy:prod").json()
    assert ok["claims"]["act"] == {"sub": "deploy-agent"} and ok["claims"]["sub"] == "sam"
    r = call("POST", "/api/deploy/prod/checkout", ok["access_token"])
    assert r.status_code == 200 and r.json()["data"]["on_behalf_of"] == "sam"
    assert delegated("dana", "deploy:prod").status_code == 403


def test_bad_secret_and_forged_token():
    assert cc("deploy-agent", "nope", "logs:read").status_code == 401
    t = cc("deploy-agent", "deploy-demo-secret", "logs:read").json()["access_token"]
    head, body, sig = t.split(".")
    forged = f"{head}.{body}.{sig[:-4]}AAAA"
    assert call("GET", "/api/logs/checkout", forged).json()["reason"] == "bad-signature"
    assert call("GET", "/api/logs/checkout").json()["reason"] == "no-token"


def test_expiry_uses_the_simulated_clock():
    t = cc("support-agent", "support-demo-secret", "customers:read").json()["access_token"]
    c.post("/admin/advance", json={"seconds": 301})
    assert call("GET", "/api/customers/c-101", t).json()["reason"] == "expired"


def test_revocation_cuts_off_a_live_token():
    r = cc("deploy-agent", "deploy-demo-secret", "logs:read").json()
    assert call("GET", "/api/logs/search", r["access_token"]).status_code == 200
    c.post("/oauth/revoke", json={"jti": r["claims"]["jti"]})
    assert call("GET", "/api/logs/search", r["access_token"]).json()["reason"] == "revoked"


def test_key_rotation_keeps_old_tokens_valid_and_new_kid_fetches_jwks():
    old = cc("deploy-agent", "deploy-demo-secret", "logs:read").json()["access_token"]
    assert call("GET", "/api/logs/search", old).status_code == 200
    fetches = rs.stats["jwks_fetches"]
    c.post("/admin/rotate-key")
    assert call("GET", "/api/logs/search", old).status_code == 200
    new = cc("deploy-agent", "deploy-demo-secret", "logs:read").json()["access_token"]
    assert call("GET", "/api/logs/search", new).status_code == 200
    assert rs.stats["jwks_fetches"] == fetches + 1
    assert [k["kid"] for k in c.get("/.well-known/jwks.json").json()["keys"]] == ["k1", "k2"]


def test_vault_read_requires_delegation_and_discovery_lists_grants():
    t = delegated("sam", "vault:read").json()["access_token"]
    assert call("GET", "/api/vault/db-password", t).json()["data"]["value"].endswith("(masked)")
    d = c.get("/.well-known/openid-configuration").json()
    assert TOKEN_EXCHANGE in d["grant_types_supported"]


def test_audit_records_denials():
    call("GET", "/api/logs/checkout")
    cc("deploy-agent", "deploy-demo-secret", "deploy:prod")
    log = c.get("/api/state").json()["audit"]
    assert [e["allowed"] for e in log] == [False, False]
