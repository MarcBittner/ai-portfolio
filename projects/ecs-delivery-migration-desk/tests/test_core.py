from ecsdelivery import evaluate, llm, migration, pipeline, stack


def test_module_catalog_covers_the_stack():
    resources = {r for m in stack.MODULES.values() for r in m["resources"]}
    for r in ("aws_ecs_service", "aws_iam_role", "aws_s3_bucket", "aws_kms_key", "aws_secretsmanager_secret", "aws_lb", "aws_service_discovery_service", "aws_msk_cluster", "aws_db_instance"):
        assert r in resources


def test_stack_render_has_per_env_account_and_module_calls():
    for env in stack.ENV_ORDER:
        s = stack.render(env)
        assert s["env"] == env and s["account"] == stack.ENVS[env]["account"]
        assert 'module "service"' in s["hcl"] and 'module "ci-oidc"' in s["hcl"]
        assert f'platform/{env}/terraform.tfstate' in s["hcl"]


def test_plan_review_verdicts_and_rules():
    dev = stack.review("dev-add-worker")
    assert dev["verdict"] == "pass" and dev["findings"] == []
    staging = stack.review("staging-scale-capacity")
    assert staging["verdict"] == "needs_review"
    assert {f["rule"] for f in staging["findings"]} == {"cost-jump", "protection-off", "log-retention"}
    prod = stack.review("prod-rds-upgrade")
    assert prod["verdict"] == "block"
    assert {"stateful-destroy", "open-ingress", "iam-wildcard", "public-bucket"} <= {f["rule"] for f in prod["findings"]}
    ci = stack.review("prod-ci-oidc-role")
    assert ci["verdict"] == "block"
    assert {"long-lived-credential", "oidc-subject-wildcard", "hardcoded-secret"} <= {f["rule"] for f in ci["findings"]}


def test_pipeline_audit_good_and_bad_samples():
    good = pipeline.audit("oidc-digest-release")
    assert good["verdict"] == "pass" and good["findings"] == []
    assert good["checks"] == {"oidc": True, "reusable": True, "digest": True}
    bad = pipeline.audit("static-keys-latest")
    assert bad["verdict"] == "block"
    rules = {f["rule"] for f in bad["findings"]}
    assert {"static-keys", "oidc-missing", "mutable-tag", "no-auto-rollback", "no-environment"} <= rules
    shared = pipeline.audit("shared-role-tag-promote")
    assert "shared-deploy-role" in {f["rule"] for f in shared["findings"]}
    gates = pipeline.audit("prod-without-gates")
    assert {"no-auto-rollback", "prod-unapproved"} <= {f["rule"] for f in gates["findings"]}


def test_generated_workflow_passes_the_same_audit():
    gen = pipeline.generate("Claims API")
    assert gen["service"] == "claims-api"
    assert set(gen["files"]) == {"reusable-build.yml", "release.yml"}
    pipeline.WORKFLOWS["_test_generated"] = {"title": "generated", "files": gen["files"], "expect": {}}
    try:
        audit = pipeline.audit("_test_generated")
    finally:
        pipeline.WORKFLOWS.pop("_test_generated", None)
    assert audit["verdict"] == "pass"


def test_migration_rolls_back_failed_deploys_only():
    healthy = migration.run("claims-api-healthy")
    assert healthy["outcome"] == "promoted" and healthy["active_revision"] == 42 and healthy["rollback_command"] is None
    bad = migration.run("claims-api-wrong-health-path")
    assert bad["outcome"] == "rolled_back" and bad["active_revision"] == 41 and bad["rolled_back_at"] == "10%"
    assert "--task-definition claims-api:41" in bad["rollback_command"]
    leak = migration.run("notifications-worker-memory-leak")
    assert leak["outcome"] == "rolled_back" and leak["active_revision"] == 17 and leak["rolled_back_at"] == "50%"
    assert "error_rate_pct" in leak["breached"]
    assert len(migration.run("notifications-worker-clean")["stages"]) == 3


def test_task_definition_templates_secrets_and_digest():
    td = migration.task_definition("claims-api")
    container = td["containerDefinitions"][0]
    assert container["image"].startswith("ghcr.io/platform/claims-api@sha256:")
    assert container["readonlyRootFilesystem"] is True
    assert {s["name"] for s in container["secrets"]} == {"DB_PASSWORD", "JWT_SIGNING_KEY"}
    assert all("valueFrom" in s and "value" not in s for s in container["secrets"])
    env_names = {e["name"] for e in container["environment"]}
    assert "DB_PASSWORD" not in env_names


def test_llm_grounding_rejects_numbers_not_in_facts():
    facts, template = llm.stack_facts(stack.review("prod-rds-upgrade"))
    assert llm.grounded(template, facts)
    assert not llm.grounded("This changes 99 resources.", facts)
    assert llm.narrate(facts, template).tier == "offline"


def test_evaluate_passes_all_seeded_cases():
    report = evaluate.run()
    assert report["passed"] and report["passed_count"] == report["total"] and report["total"] >= 13
