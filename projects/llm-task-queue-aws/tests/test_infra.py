from llmqueue.infra import InfraParams, cost, lint, render


def failed(p):
    return {c["id"] for c in lint(render(p)) if not c["pass"]}


def test_default_plan_passes_every_check():
    assert failed(InfraParams()) == set()


def test_sloppy_plan_fails_every_check():
    assert failed(InfraParams(sloppy=True)) == {"iam-no-wildcard", "sqs-has-dlq", "rds-encrypted", "rds-private", "s3-public-block", "cloudfront-oac", "ecs-private-subnets"}


def test_cost_scales_with_workers_and_multi_az():
    base = cost(InfraParams(worker_tasks=4))["total_monthly_usd"]
    assert cost(InfraParams(worker_tasks=40))["total_monthly_usd"] > base
    assert cost(InfraParams(worker_tasks=4, multi_az=False))["total_monthly_usd"] < base
