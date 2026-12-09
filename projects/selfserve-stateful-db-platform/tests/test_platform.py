import yaml

from dbplatform import evaluate, llm, policy, render, rollout
from dbplatform.samples import SAMPLES
from dbplatform.spec import Spec, merge, read_request

PROD = Spec(team="checkout", env="prod", area="eu", shards=2, replicas=3, memory_gb=64, disk_gb=2000, peak_qps=900)


def test_reads_the_guided_request():
    spec, _ = merge(read_request(SAMPLES[0]["text"]), {})
    assert spec == Spec(team="checkout", env="prod", area="eu", shards=2, replicas=3, memory_gb=64, disk_gb=2000, peak_qps=900, retention_days=90)


def test_negated_public_is_private():
    assert read_request("Do not expose it publicly.")["exposure"] == "private"
    assert read_request("make it public")["exposure"] == "public"


def test_request_beats_model_and_model_cannot_go_public():
    spec, rows = merge({"replicas": 3}, {"replicas": 1, "exposure": "public", "env": "staging", "shards": 999})
    assert (spec.replicas, spec.exposure, spec.env, spec.shards) == (3, "private", "staging", 1)
    by = {r["field"]: r for r in rows}
    assert "ignored" in by["exposure"]["note"] and by["env"]["source"] == "model"


def test_risky_request_is_blocked_and_fixes_clear_it():
    spec, _ = merge(read_request(SAMPLES[1]["text"]), {})
    findings = policy.check(spec)
    assert {"no-public-database", "prod-needs-3-replicas"} <= {f["rule"] for f in findings}
    fixed = {k: v for k, v in spec.to_dict().items() if k not in ("region", "name")}
    for f in findings:
        fixed.update(f["fix"])
    assert not policy.blocked(policy.check(Spec(**fixed)))


def test_artefacts_parse_and_plan_id_tracks_content():
    a = render.artefacts(PROD)
    values = yaml.safe_load(a["files"]["deploy/clusters/aws/eu-west-1/checkout-prod.yaml"])
    assert values["replicasPerShard"] == 3 and values["service"]["internalOnly"] is True
    assert "automated" not in yaml.safe_load(a["files"]["deploy/argocd/checkout-prod.yaml"])["spec"]["syncPolicy"]
    assert a["plan_id"] != render.artefacts(PROD, bad_memory_limit=True)["plan_id"]


def test_rollout_gate_and_diagnosis():
    ok = rollout.run(PROD, "none")
    assert ok["status"] == "succeeded" and ok["upgraded"] == 6 and ok["peak_p99"] < rollout.P99_SLO_MS
    for fault, cause in (("bad-memory-limit", "memory-limit-too-low"), ("slow-disk", "degraded-volume")):
        bad = rollout.run(PROD, fault)
        assert bad["status"] == "rolled-back" and bad["upgraded"] == 0
        assert rollout.diagnose(bad["events"])["cause"] == cause
    assert rollout.diagnose(["something else"])["cause"] == "unknown"


def test_eval_gate_passes_and_is_able_to_miss():
    r = evaluate.evaluate()
    assert r["passed"] and r["misses"]


def test_model_replies_are_checked():
    assert llm.parse_json('here: {"env": "prod"} thanks') == {"env": "prod"}
    assert llm.parse_json("no json") == {}
    assert not llm.grounded("Raise it to 48 GiB.", '{"limit": 6}')


def test_apply_gates(client):
    p = client.post("/api/propose", json={"text": SAMPLES[0]["text"]}).json()
    assert p["model"]["tier"] == "offline" and not p["blocked"]
    body = {"spec": p["spec"], "plan_id": p["plan_id"]}
    assert client.post("/api/apply", json=body).status_code == 403
    assert client.post("/api/apply", json={**body, "plan_id": "stale", "approver": "a"}).status_code == 409
    assert client.post("/api/apply", json={**body, "approver": "a"}).json()["status"] == "succeeded"
    risky = client.post("/api/propose", json={"text": SAMPLES[1]["text"]}).json()
    assert client.post("/api/apply", json={"spec": risky["spec"], "plan_id": risky["plan_id"], "approver": "a"}).status_code == 409
    assert client.post("/api/plan", json={"spec": {"shards": 999}}).status_code == 422


def test_pages(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "Self-service database platform" in client.get("/").text


def test_rules_pass_skips_the_model(client):
    p = client.post("/api/propose", json={"text": SAMPLES[0]["text"], "use_model": False}).json()
    assert p["model"]["tier"] == "rules"
