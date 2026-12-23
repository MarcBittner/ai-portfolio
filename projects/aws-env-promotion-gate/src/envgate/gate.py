from .rules import evaluate
from .terraform import BASELINE, ENVIRONMENTS, Resource, parse

ORDER = tuple(ENVIRONMENTS)
# Invented monthly prices in US dollars, used only to show the direction of a cost change.
NODE_PRICE = {"t3.medium": 30, "m6i.large": 70, "m6i.xlarge": 140, "m6i.4xlarge": 560}
DB_PRICE = {"db.t3.medium": 60, "db.r6g.large": 190, "db.r6g.2xlarge": 760}
STATEFUL = {"aws_db_instance": ("identifier", "engine"), "aws_s3_bucket": ("bucket",)}


def monthly_cost(resources: dict[str, Resource]) -> int:
    total = 0
    for res in resources.values():
        if res.type == "aws_eks_node_group":
            scaling = (res.body.get("scaling_config") or [{}])[0]
            kind = str((res.body.get("instance_types") or [""])[0])
            size = scaling.get("desired_size", 0)
            total += NODE_PRICE.get(kind, 100) * (size if isinstance(size, int) else 0)
        elif res.type == "aws_db_instance":
            price = DB_PRICE.get(str(res.body.get("instance_class")), 200)
            total += price * (2 if res.body.get("multi_az") is True else 1)
    return total


def plan(before: dict[str, Resource], after: dict[str, Resource]) -> list[dict]:
    steps = []
    for address in sorted(before.keys() | after.keys()):
        old, new = before.get(address), after.get(address)
        if old is None:
            steps.append({"action": "create", "address": address, "detail": "", "data_loss": False})
        elif new is None:
            steps.append({"action": "destroy", "address": address, "detail": "",
                          "data_loss": old.type in STATEFUL})
        elif old.body != new.body:
            changed = sorted(k for k in old.body.keys() | new.body.keys() if old.body.get(k) != new.body.get(k))
            replaced = any(k in STATEFUL.get(old.type, ()) for k in changed)
            steps.append({"action": "replace" if replaced else "change", "address": address,
                          "detail": ", ".join(changed), "data_loss": replaced})
    return steps


def check(text: str) -> dict:
    environments, findings = [], {}
    for env in ORDER:
        before, after = parse(BASELINE, env), parse(text, env)
        steps = plan(before, after)
        found = evaluate(after, env)
        for f in found:
            entry = findings.setdefault(f.id, {"id": f.id, "control": f.control, "address": f.address,
                                               "title": f.title, "why": f.why, "fix": f.fix, "environments": []})
            entry["environments"].append(env)
        blocked = bool(found) or any(s["data_loss"] for s in steps)
        environments.append({"name": env, "blocked": blocked, "plan": steps, "findings": len(found),
                             "monthly_cost": monthly_cost(after),
                             "cost_delta": monthly_cost(after) - monthly_cost(before)})
    return {"passed": not any(e["blocked"] for e in environments),
            "environments": environments, "findings": list(findings.values())}


def deploy(text: str, env: str, completed: list[str], fail_health: bool) -> dict:
    position = ORDER.index(env)
    missing = [e for e in ORDER[:position] if e not in completed]
    if missing:
        return {"status": "refused", "log": [f"{env} needs a healthy deploy to {missing[0]} first."]}
    report = check(text)
    # A change must be clean everywhere before it enters the first environment.
    if not report["passed"]:
        return {"status": "refused", "log": ["The checks have not passed, so nothing was deployed."]}
    steps = report["environments"][position]["plan"]
    log = [f"terraform plan ({env}): {len(steps)} resource(s) to apply", f"terraform apply ({env}): done",
           "kubectl rollout status deployment/claims-api"]
    if fail_health:
        log += ["health check: /claims/status answered 503 three times",
                f"rollback: previous release restored in {env}; promotion stopped"]
        return {"status": "rolled_back", "log": log}
    log.append("health check: /claims/status answered 200")
    return {"status": "healthy", "log": log}
