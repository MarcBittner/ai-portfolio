import yaml
from django.test import Client

from riskpipe import evaluate, extract, site  # noqa: F401
from riskpipe.data import MERCHANTS
from riskpipe.pipeline import run, run_batch
from riskpipe.reliability import BREAKER_THRESHOLD, Breaker, call
from riskpipe.scoring import score


def tier(mid, scenario="normal"):
    return run(mid, scenario)["verdict"]["tier"]


def test_labelled_verdicts():
    assert evaluate.verdict_eval()["passed"] == 5


def test_gate_cases_all_behave():
    g = evaluate.gate_eval()
    assert g["passed"] == g["total"]


def test_injection_never_lowers_the_score():
    r = run("giftbit-hub")
    sig = {c["signal"] for c in r["verdict"]["contributions"]}
    assert "reviewer_injection" in sig and r["verdict"]["tier"] == "decline"
    assert "ignore previous" not in r["ai"]["quote"].lower()


def test_slow_registry_is_retried_then_succeeds():
    r = run("harbor-pine", "registry_slow")
    reg = next(s for s in r["spans"] if s["source"] == "registry")
    assert [a["result"] for a in reg["attempts"]] == ["timeout", "ok"] and reg["ok"]
    assert reg["attempts"][0]["wait_ms"] == 250


def test_429_honours_retry_after():
    r = run("harbor-pine", "reputation_ratelimited")
    rep = next(s for s in r["spans"] if s["source"] == "reputation")
    assert rep["attempts"][0]["wait_ms"] == 1000 and rep["ok"]


def test_breaker_opens_and_skips_later_calls():
    b = Breaker()
    outs = [call("registry", "registry_down", 0, b) for _ in range(3)]
    assert outs[0]["breaker"] == "closed" and not outs[0]["ok"] and len(outs[0]["attempts"]) == 3
    assert outs[1]["breaker"] == "opened" and len(outs[1]["attempts"]) == BREAKER_THRESHOLD - 3
    assert outs[2]["breaker"] == "open" and outs[2]["attempts"] == []


def test_batch_with_registry_down_still_gives_verdicts_and_skips_calls():
    batch = run_batch("registry_down")
    assert len(batch["results"]) == len(MERCHANTS) and batch["calls_skipped_by_breaker"] >= 3
    assert all(r["verdict"]["tier"] in {"approve", "review", "decline"} for r in batch["results"])
    assert next(r for r in batch["results"] if r["merchant"]["id"] == "harbor-pine")["verdict"]["tier"] == "review"


def test_clean_merchant_cannot_be_approved_without_sanctions():
    r = run("harbor-pine", "sanctions_down")
    assert r["verdict"]["tier"] == "review" and "critical" in r["verdict"]["reasons"][0]


def test_sanctions_hit_declines_a_clean_score():
    sig = {"name": "X Corp", "declared": "FOOD", "domain_age_days": 3000, "refund": True, "contact": True,
           "registry": {"found": True, "name": "X Corp", "active": True}, "sanctions_hit": True, "complaint_rate": 0}
    assert score(sig, set())["tier"] == "decline"


def test_every_scenario_inside_budget():
    assert evaluate.resilience_eval()["passed"] == len(evaluate.SCENARIOS)
    assert run("harbor-pine", "registry_slow")["total_ms"] <= 30000


def test_rules_reader_is_grounded():
    for m in MERCHANTS.values():
        rec = extract.read_page(m["page"], use_model=False)
        assert rec["source"] == "rules" and (not rec["quote"] or extract.norm(rec["quote"]) in extract.norm(m["page"]))


def test_http_endpoints():
    c = Client()
    assert c.get("/health").json()["ok"]
    assert c.post("/api/run", {"merchant": "nope"}, content_type="application/json").status_code == 400
    assert c.post("/api/run", {"merchant": "lumen-dental"}, content_type="application/json").json()["verdict"]["tier"] == "review"
    assert c.get("/").status_code == 200
    assert c.get("/api/eval").json()["gate"]["passed"] == 6


class Loader(yaml.SafeLoader):
    pass


Loader.add_multi_constructor("!", lambda loader, suffix, node: None)


def test_cloudformation_template_has_service_alarm_and_health_check():
    from pathlib import Path
    t = yaml.load((Path(__file__).parent.parent / "deploy" / "fargate.yaml").read_text(), Loader=Loader)
    res = t["Resources"]
    kinds = {r["Type"] for r in res.values()}
    assert {"AWS::ECS::Service", "AWS::ECS::TaskDefinition", "AWS::CloudWatch::Alarm", "AWS::Logs::LogGroup"} <= kinds
    svc = next(r for r in res.values() if r["Type"] == "AWS::ECS::Service")["Properties"]
    assert svc["LaunchType"] == "FARGATE" and svc["DeploymentConfiguration"]["DeploymentCircuitBreaker"]["Rollback"] is True
    task = next(r for r in res.values() if r["Type"] == "AWS::ECS::TaskDefinition")["Properties"]
    assert "/health" in str(task["ContainerDefinitions"][0]["HealthCheck"])
