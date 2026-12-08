import pytest
from fastapi.testclient import TestClient

from rollout import agent, doctor, identity, llm, sites
from rollout.api import app
from rollout.evaluate import run_eval

client = TestClient(app)


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.mark.parametrize("site", list(sites.SITES))
def test_clean_install_runs(site):
    result = agent.run(sites.site_config(site))
    assert result["ok"] and "address mismatch" in result["answer"]


def test_every_fault_breaks_and_gate_passes():
    for fault in sites.FAULTS:
        assert not agent.run(sites.apply_fault(sites.site_config("cloud"), fault))["ok"]
    assert run_eval()["gate_passed"]


def test_unplanned_fault_abstains():
    cfg = sites.apply_fault(sites.site_config("cloud"), "ticket_quota")
    diag = doctor.diagnose(agent.run(cfg))
    assert diag["verdict"] == "unknown" and diag["fault"] is None


def test_token_checks():
    claims = {"aud": identity.AUDIENCE, "exp": identity.NOW + 1, "groups": ["support-readonly"]}
    token = identity.mint("k1", claims)
    assert identity.verify(token, ["k1"], "groups") == {"crm:read"}
    head, body, _ = token.split(".")
    with pytest.raises(identity.AuthError, match="signature"):
        identity.verify(f"{head}.{body}.AAAA", ["k1"], "groups")
    with pytest.raises(identity.AuthError, match="expired"):
        identity.verify(identity.mint("k1", claims | {"exp": 0}), ["k1"], "groups")


def test_wrong_model_proposal_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat",
                        lambda *a, **k: llm.Reply("open_ticket", "fallback", "small", 1, 1))
    result = agent.run(sites.site_config("cloud"))
    assert result["ok"] and result["model"]["agreed"] < result["model"]["asked"]
    assert any("rejected" in s["detail"] for s in result["spans"])


def test_api_break_fix_rerun():
    body = {"site": "onprem", "faults": ["egress_block"]}
    broken = client.post("/run", json=body).json()
    assert broken["diagnosis"]["fault"] == "egress_block"
    assert client.post("/run", json=body | {"fixed": ["egress_block"]}).json()["ok"]
    assert client.post("/run", json={"site": "nope"}).status_code == 422
    assert client.get("/health").status_code == 200


def test_customer_update_is_checked():
    source = "Error: timed out after 3000 ms"
    assert doctor.check_update("The lookup took over 3000 ms. We will adjust it.", source) == ""
    assert "numbers" in doctor.check_update("It failed 17 times.", source)
    assert "solved" in doctor.check_update("This is now fixed.", source)
    assert "cut off" in doctor.check_update("We are going to", source)
