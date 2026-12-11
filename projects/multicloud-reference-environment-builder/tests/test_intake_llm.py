import json
import urllib.error

import pytest

from refenv import intake, llm
from refenv.data import SCENARIOS
from refenv.engine import review


def test_rules_read_the_guided_brief():
    f = intake.by_rules(SCENARIOS["storefront-api"].brief)
    assert f["name"] == "storefront-api" and f["replicas"] == 3 and f["slo"] == 99.95 and f["budget_usd"] == 600
    assert f["storage_gb"] == 20 and f["queue"] is True and f["port"] == 8000 and f["host"] == "shop.acme-demo.com"
    assert f["image"] == "ghcr.io/acme-shop/storefront-api" and f["clouds"] == ["aws", "gcp", "azure"]


def test_intake_offline_labels_itself(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = intake.intake("two replicas on AWS")
    assert out["tier"] == "offline" and "text rules" in out["label"]
    assert {f["field"]: f["source"] for f in out["fields"]}["replicas"] == "text rule"


def test_model_field_kept_only_if_brief_backs_it(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(intake, "_ask", lambda *a: ({"slo": 99.9, "storage_gb": 500, "queue": True, "bogus": 1}, "fallback", "small model"))
    out = intake.intake("A small shop that needs 99.9 percent uptime and 20 GB of space")
    got = {f["field"]: (f["value"], f["source"]) for f in out["fields"]}
    assert got["slo"] == (99.9, "model, confirmed in the brief")
    assert got["storage_gb"][1] == "text rule" and got["storage_gb"][0] == 20
    assert "queue" not in got and "bogus" not in got


@pytest.mark.parametrize("fn", [lambda *a: (_ for _ in ()).throw(urllib.error.URLError("down")), lambda *a: (_ for _ in ()).throw(TimeoutError())])
def test_intake_survives_gateway_failure(monkeypatch, fn):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(intake, "_ask", fn)
    assert intake.intake("three replicas")["tier"] == "offline"


def test_handoff_template_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    facts, template = llm.handoff_facts(review(SCENARIOS["storefront-api"].text))
    out = llm.explain(facts, template)
    assert out.tier == "offline" and "392.68" in out.text and out.grounded


def test_grounding_rejects_invented_numbers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    facts, template = "Cost $393 a month, 2 clouds.", "tmpl 393"
    monkeypatch.setattr(llm, "_gateway", lambda *a: ("It costs $999 a month.", "fallback", "small model"))
    out = llm.explain(facts, template)
    assert out.text == template and not out.grounded
    monkeypatch.setattr(llm, "_gateway", lambda *a: ("It costs $393 a month on 2 clouds.", "fallback", "small model"))
    assert llm.explain(facts, template).grounded


def test_rounding_of_a_fact_is_accepted_but_not_a_different_number():
    assert llm.grounded("About $393 a month.", "Cost $392.68 a month.")
    assert llm.grounded("Uptime 99.99%.", "uptime 99.99% target 99.95%")
    assert not llm.grounded("About $400 a month.", "Cost $392.68 a month.")


def test_gateway_offline_tier_uses_template(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda *a: ("anything 77", "offline", "offline text"))
    assert llm.explain("f 1", "tmpl").text == "tmpl"


def test_json_roundtrip_of_review():
    json.dumps(review(SCENARIOS["risky-service"].text))


def test_managed_kubernetes_names_pick_clouds():
    from refenv.intake import by_rules

    assert by_rules("Run it on GKE and AKS.")["clouds"] == ["gcp", "azure"]
    assert by_rules("Our EKS cluster only.")["clouds"] == ["aws"]
