"""One service spec -> Terraform module call and Pulumi component call, with plan-time policy checks."""
from __future__ import annotations

from pydantic import BaseModel, Field

OWNERS = {"payments", "ledger", "risk", "cards"}


class ServiceSpec(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9-]{2,30}$")
    owner: str
    replicas: int = Field(ge=1, le=200)
    cpu: str = "500m"
    memory: str = "1Gi"
    database: bool = False
    topic_partitions: int = Field(default=0, ge=0, le=96)
    consumers: int = Field(default=0, ge=0, le=96)
    redis: bool = False
    public: bool = False


def check(spec: ServiceSpec) -> list[dict]:
    out = []

    def rule(rid: str, ok: bool, msg: str) -> None:
        out.append({"rule": rid, "ok": ok, "message": msg})

    rule("owner-known", spec.owner in OWNERS, f"owner '{spec.owner}' must be one of {sorted(OWNERS)}")
    rule("consumers-fit-partitions", spec.consumers <= spec.topic_partitions or spec.topic_partitions == 0,
         "consumers beyond the partition count sit idle")
    rule("replicas-ha", spec.replicas >= 3, "at least 3 replicas across zones")
    rule("no-public-ledger", not (spec.public and spec.database),
         "a public service may not own a ledger database directly")
    return out


def terraform(spec: ServiceSpec) -> str:
    lines = [f'module "{spec.name}" {{', '  source = "../modules/paved-service"',
             f'  name     = "{spec.name}"', f'  owner    = "{spec.owner}"', f"  replicas = {spec.replicas}",
             f'  cpu      = "{spec.cpu}"', f'  memory   = "{spec.memory}"']
    if spec.database:
        lines.append("  cockroach_database = true")
    if spec.topic_partitions:
        lines += [f"  kafka_partitions   = {spec.topic_partitions}", f"  kafka_consumers    = {spec.consumers}"]
    if spec.redis:
        lines.append("  redis_cache        = true")
    if spec.public:
        lines.append("  ingress            = \"public\"")
    lines.append("}")
    return "\n".join(lines)


def pulumi(spec: ServiceSpec) -> str:
    args = [f'name="{spec.name}"', f'owner="{spec.owner}"', f"replicas={spec.replicas}",
            f'cpu="{spec.cpu}"', f'memory="{spec.memory}"']
    if spec.database:
        args.append("cockroach_database=True")
    if spec.topic_partitions:
        args += [f"kafka_partitions={spec.topic_partitions}", f"kafka_consumers={spec.consumers}"]
    if spec.redis:
        args.append("redis_cache=True")
    if spec.public:
        args.append('ingress="public"')
    body = ",\n    ".join(args)
    return f"from platform_components import PavedService\n\nPavedService(\n    {body},\n)"


def expansion(spec: ServiceSpec) -> list[str]:
    res = ["Deployment + HPA + PodDisruptionBudget (EKS)", "ServiceAccount with least-privilege IAM role",
           "Datadog monitor and on-call route for the owner"]
    if spec.database:
        res.append("CockroachDB database, role, and hash-sharded primary keys by default")
    if spec.topic_partitions:
        res.append(f"MSK topic with {spec.topic_partitions} partitions and a consumer-lag alarm")
    if spec.redis:
        res.append("ElastiCache Redis keyspace with an eviction alarm")
    if spec.public:
        res.append("Load balancer, WAF rule set, rate limits")
    return res
