import hashlib
import json

from pydantic import BaseModel, Field

ENVIRONMENTS = ["dev", "staging", "prod"]


class Spec(BaseModel):
    """One team's request for a data product, as it would arrive in a pull request."""

    product: str = Field("test-stand-telemetry", pattern=r"^[a-z][a-z0-9-]{2,30}$")
    team: str = Field("reactor-test", pattern=r"^[a-z][a-z0-9-]{2,30}$")
    stream_kms: bool = False
    consumer_iam: str = Field("wildcard", pattern="^(wildcard|scoped)$")
    private_endpoints: bool = False
    cluster_policy: bool = False
    pii_mask: bool = False
    checkpoint_every: int = Field(2000, ge=50, le=5000)
    idempotent_writes: bool = False
    guardrail: bool = False
    knowledge_base_scoped: bool = False


DRAFT = Spec()
TEMPLATE = Spec(
    stream_kms=True,
    consumer_iam="scoped",
    private_endpoints=True,
    cluster_policy=True,
    pii_mask=True,
    checkpoint_every=250,
    idempotent_writes=True,
    guardrail=True,
    knowledge_base_scoped=True,
)


def digest(spec: Spec) -> str:
    body = json.dumps(spec.model_dump(), sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()[:12]
