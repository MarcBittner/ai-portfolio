import pytest

from idflow import corpus
from idflow.agent import generate
from idflow.flow import (
    build_flow,
    check_flow,
    exchange,
    factor_ranking,
    parse_requirements,
    policy,
    run_login,
)
from idflow.health import apply_fix, diagnose


def _ctx(cid="retail-passwordless"):
    c = corpus.build(cid)
    req = parse_requirements(c.notes)
    pol = policy(req, c, factor_ranking(req)[0])
    return c, req, pol


def test_parse_requirements_retail():
    r = parse_requirements(corpus.build("retail-passwordless").notes)
    assert r["primary_method"] == "passkey" and r["agent_ttl_min"] == 10
    assert r["users_k"] == 120 and r["legacy_hash"] == "bcrypt"
    assert r["sensitive_scopes"] == ["payments:write"] and r["excluded_factors"] == ["sms"]
    assert r["profile_fields"] == ["phone", "birthday"] and r["sso_protocols"] == ["SAML"]


def test_parse_requirements_b2b_and_lender():
    b = parse_requirements(corpus.build("b2b-saas-federation").notes)
    assert b["primary_method"] == "magic_link" and b["agent_ttl_min"] == 15
    assert b["directory"] == ["Entra ID", "Google Workspace"]
    ln = parse_requirements(corpus.build("lending-agent-assistant").notes)
    assert ln["sso_protocols"] == ["OIDC", "SAML"] and ln["sensitive_scopes"] == ["loans:approve"]


def test_factor_ranking_excludes_sms_and_follows_primary():
    c, req, _ = _ctx()
    assert factor_ranking(req) == ["passkey", "totp", "push"]
    assert factor_ranking({**req, "primary_method": "magic_link"})[0] == "totp"


def test_flow_is_valid_and_broken_flow_is_caught():
    c, req, _ = _ctx()
    flow = build_flow(req, c, "totp")
    assert check_flow(flow) == []
    flow["steps"]["profile"]["next"] = "session"
    assert any("step-up" in p for p in check_flow(flow))
    flow["steps"]["auth"]["next"] = "nowhere"
    assert any("missing step" in p for p in check_flow(flow))
    loop = build_flow(req, c, "totp")
    loop["steps"]["legacy"]["on_fail"] = "legacy"
    loop["steps"]["legacy"]["next"] = "legacy"
    assert any("cannot reach" in p for p in check_flow(loop))


def test_login_replay_paths():
    c, req, _ = _ctx()
    flow = build_flow(req, c, "passkey")
    runs = {p["label"]: run_login(flow, c.config, p) for p in c.config["logins"]}
    outs = [(r["outcome"], r["acr"]) for r in runs.values()]
    assert outs == [("session", "passkey"), ("session", "legacy_migrated"),
                    ("session", "sso"), ("deny", None)]
    first = next(iter(runs.values()))
    assert first["asked"] == ["phone"]


def test_exchange_intersects_and_gates():
    _, _, pol = _ctx()
    grants = {"u2": ["orders:read"], "u4": ["orders:read", "payments:write"]}
    r = exchange(pol, grants, "u2", ["orders:read", "cart:write", "admin:all"], False)
    assert r["issued"] == ["orders:read"]
    assert r["denied"] == {"cart:write": "the user does not hold it",
                           "admin:all": "not in the tool manifest"}
    assert exchange(pol, grants, "u4", ["payments:write"], False)["denied"] == {
        "payments:write": "needs step-up"}
    ok = exchange(pol, grants, "u4", ["payments:write"], True, ttl_s=99999)
    assert ok["issued"] == ["payments:write"] and ok["claims"]["expires_in"] == 600
    assert ok["claims"]["act"] == {"sub": "agent:assistant"}


@pytest.mark.parametrize("defect", corpus.DEFECTS[1:])
@pytest.mark.parametrize("cid", corpus.sample_ids())
def test_each_defect_is_diagnosed_alone_blocks_and_fix_restores(cid, defect):
    base = corpus.build(cid)
    r = generate(corpus.inject(base, defect))
    assert [f["code"] for f in r["analysis"]["findings"]] == [defect]
    assert r["status"] == "NOT READY"
    fixed = apply_fix(corpus.inject(base, defect), r["plan"]["policy"], defect)
    assert generate(fixed)["status"] == "READY"


def test_clean_customers_ready_and_lender_ships_broken():
    for cid in corpus.sample_ids():
        assert generate(corpus.build(cid))["status"] == "READY"
    c, _, pol = _ctx("lending-agent-assistant")
    shipped = corpus.sample("lending-agent-assistant")
    f = diagnose(shipped, pol)
    assert [x["code"] for x in f] == ["scope_escalation"]
    assert "x2" in f[0]["evidence"][0] and "documents:read" in f[0]["evidence"][0]


def test_risks_carry_sources():
    r = generate(corpus.sample("lending-agent-assistant"))["analysis"]["risks"]
    assert r and all(x["source"] for x in r)
    assert r[0]["level"] == "blocker"
