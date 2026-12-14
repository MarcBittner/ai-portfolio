import pytest

from gcp_foundation import advise, data, planreview, sim


def kinds(env):
    return [f["kind"] for f in advise.findings(env)]


def test_seed_metrics_exact():
    assert sim.metrics(data.seed_env()) == {
        "primitive_sas": 4, "unused_perms": 79, "open_ingress": 1, "sql_gaps": 4, "drifted": 14,
        "pipeline_gaps": 3}


def test_five_findings_in_urgency_order():
    assert kinds(data.seed_env()) == ["open_ingress", "iam_overgrant", "sql_recovery", "pipeline_gaps", "tf_drift"]


def test_editor_has_24_permissions_and_min_cover_is_smaller():
    assert len(data.ROLE_PERMS["roles/editor"]) == 24
    roles, left = sim.min_cover(data.seed_env()["service_accounts"][0]["used"])
    assert left == [] and roles == ["roles/artifactregistry.writer", "roles/container.developer",
                                    "roles/iam.serviceAccountUser", "roles/run.developer"]


def test_uncoverable_permission_blocks_narrowing():
    env = data.seed_env()
    env["service_accounts"][1]["used"].append("legacy.exports.run")
    b = advise.blast(env, "iam:narrow:2")
    assert b["blocked"] and "no predefined role covers api-runtime: legacy.exports.run" in str(b["checks"])


def test_closing_open_rule_blocked_by_live_traffic_restrict_passes():
    f = advise.findings(data.seed_env())[0]
    assert f["blast"]["blocked"] and "1,420 legitimate connections" in f["blast"]["checks"][0]["detail"]
    assert f["alternative"]["id"] == "net:restrict:allow-pg-any" and not f["alternative"]["blast"]["blocked"]
    env = sim.apply_change(data.seed_env(), f["alternative"]["id"])
    assert sim.metrics(env)["open_ingress"] == 0
    assert env["firewall"][0]["src"] == ["203.0.113.0/24"]


def test_iam_wave_then_rest():
    env = data.seed_env()
    f = next(x for x in advise.findings(env) if x["kind"] == "iam_overgrant")
    assert f["blast"]["blocked"] and f["alternative"]["id"] == "iam:narrow:2"
    env = sim.apply_change(env, "iam:narrow:2")
    f = next(x for x in advise.findings(env) if x["kind"] == "iam_overgrant")
    assert f["id"] == "iam:narrow:2" and not f["blast"]["blocked"]
    env = sim.apply_change(env, f["id"])
    assert "iam_overgrant" not in kinds(env)


def test_sql_cost_is_exact():
    i = data.seed_env()["sql"][0]
    assert sim.backup_usd(i) == 40.32
    assert sim.backup_usd(i, 14, True) == 82.32
    assert sim.sql_gaps(data.seed_env(), i) == ["backup_retention", "pitr", "deletion_protection", "restore_test"]
    f = next(x for x in advise.findings(data.seed_env()) if x["kind"] == "sql_recovery")
    assert "$42.00/month" in f["rationale"] and not f["blast"]["blocked"]


def test_non_phi_database_is_not_flagged():
    assert all(f["target"] != "pg-staging" for f in advise.findings(data.seed_env()))


def test_terraform_waves_respect_limits_and_converge():
    env = data.seed_env()
    f = next(x for x in advise.findings(env) if x["kind"] == "tf_drift")
    assert f["blast"]["blocked"]
    assert [c["ok"] for c in f["blast"]["checks"]] == [False, False, True]
    sizes = []
    for _ in range(6):
        f = next((x for x in advise.findings(env) if x["kind"] == "tf_drift"), None)
        if f is None:
            break
        cid = f["id"] if not f["blast"]["blocked"] else f["alternative"]["id"]
        assert not advise.blast(env, cid)["blocked"]
        sizes.append(int(cid.split(":")[-1]))
        env = sim.apply_change(env, cid)
    assert sizes == [8, 4, 1, 1] and sim.metrics(env)["drifted"] == 0


def test_pipeline_young_key_is_not_a_gap():
    env = data.seed_env()
    env["pipeline"].update(key_age_days=40, plan_approval=True, policy_check=True)
    assert sim.pipeline_gaps(env) == []


def test_converge_clears_everything():
    end, steps = advise.converge(data.seed_env())
    assert advise.findings(end) == [] and len(steps) == 9
    assert all(c["status"] == "pass" for c in sim.evidence(end))


def test_evidence_fails_on_seed():
    ev = {c["control"]: (c["status"], c["count"]) for c in sim.evidence(data.seed_env())}
    assert ev == {"CC6.1": ("fail", 4), "CC6.6": ("fail", 1), "A1.2": ("fail", 4), "CC8.1": ("fail", 17)}


@pytest.mark.parametrize("bad", ["iam:wipe:1", "net:close", "nope", "tf:reconcile"])
def test_bad_change_ids_rejected(bad):
    with pytest.raises((ValueError, IndexError)):
        sim.apply_change(data.seed_env(), bad)


def test_plan_review_samples():
    s = planreview.SAMPLES
    r = planreview.review(s["open-db"]["plan"])
    assert r["verdict"] == "block" and r["rules"] == ["primitive_role", "public_ingress", "sa_key"]
    assert [(f["rule"], f["line"]) for f in r["findings"]] == [("public_ingress", 5), ("primitive_role", 14), ("sa_key", 16)]
    r = planreview.review(s["sql-replace"]["plan"])
    assert r["rules"] == ["stateful_replace"] and r["findings"][0]["line"] == 1 and r["plan"]["destroy"] == 1
    assert planreview.review(s["clean"]["plan"])["verdict"] == "pass"


def test_delivery_guardrail_blocks_then_passes():
    s = planreview.SAMPLES
    r = planreview.review(s["delivery-guardrail"]["plan"])
    assert r["verdict"] == "block"
    assert r["rules"] == ["plaintext_secret", "public_bucket", "unpinned_image"]
    assert [f["line"] for f in r["findings"]] == [4, 10, 16]
    assert planreview.review(s["delivery-fixed"]["plan"])["verdict"] == "pass"


def test_gke_hardening_blocks_then_passes():
    s = planreview.SAMPLES
    r = planreview.review(s["gke-hardening"]["plan"])
    assert r["verdict"] == "block"
    assert r["rules"] == ["gke_node_metadata", "gke_open_control_plane", "gke_privileged_pod"]
    assert [f["line"] for f in r["findings"]] == [7, 16, 22]
    assert planreview.review(s["gke-fixed"]["plan"])["verdict"] == "pass"


def test_plan_review_near_misses():
    plan = '''  # google_project_iam_member.m will be created
  + resource "google_project_iam_member" "m" {
      + role = "roles/cloudsql.editor"
    }
  # google_compute_instance.vm must be replaced
-/+ resource "google_compute_instance" "vm" {
    }'''
    assert planreview.review(plan)["verdict"] == "pass"
