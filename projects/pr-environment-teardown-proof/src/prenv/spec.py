"""The environment file a pull request adds: one file per client engagement."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, replace

REGIONS = {"eu": "eu-west-1", "us": "us-east-1"}
# Hosts an environment may call. Everything else is denied.
ALLOWED_EGRESS = ("packages.internal", "models.gateway.internal", "git.internal")


class SpecError(ValueError):
    pass


@dataclass(frozen=True)
class Spec:
    engagement: str
    residency: str = "eu"
    region: str = "eu-west-1"
    author: str = "engineer"
    identity: str = "federated"
    admin_access: str = "just-in-time"
    egress: tuple[str, ...] = ("packages.internal", "models.gateway.internal")
    edge: str = "internal"
    image_signed: bool = True
    sbom: str = "code+ai"
    credential_hours: int = 1
    monthly_budget: int = 900
    ai_budget: int = 150

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9-]{1,20}", self.engagement):
            raise SpecError("engagement name: 2 to 21 lowercase letters, digits or hyphens")
        choices = (("residency", REGIONS), ("region", REGIONS.values()), ("author", ("engineer", "coding-agent")),
                   ("identity", ("federated", "static-key")), ("admin_access", ("just-in-time", "standing")),
                   ("edge", ("internal", "external-waf", "external-open")), ("sbom", ("code+ai", "code-only", "none")))
        for name, allowed in choices:
            if getattr(self, name) not in allowed:
                raise SpecError(f"{name} must be one of: {', '.join(allowed)}")
        if not (1 <= self.credential_hours <= 720 and 50 <= self.monthly_budget <= 100_000 and 0 <= self.ai_budget <= 100_000):
            raise SpecError("a number is out of range")
        if len(self.egress) > 10 or any(len(h) > 80 for h in self.egress):
            raise SpecError("at most 10 egress hosts")

    def to_dict(self) -> dict:
        return {**asdict(self), "egress": list(self.egress)}

    @classmethod
    def from_dict(cls, data: dict) -> Spec:
        try:
            return cls(**{**data, "egress": tuple(data.get("egress", cls.egress))})
        except TypeError as exc:
            raise SpecError("unknown or missing field in the environment file") from exc

    def yaml(self) -> str:
        lines = [f"# environments/{self.engagement}.yaml"]
        for key, value in self.to_dict().items():
            if key == "egress":
                lines.append("egress:" + ("" if value else " []"))
                lines += [f"  - {h!s}" if h != "*" else '  - "*"' for h in value]
            else:
                lines.append(f"{key}: {str(value).lower() if isinstance(value, bool) else value}")
        return "\n".join(lines)


def fixed(spec: Spec) -> Spec:
    """The smallest change that satisfies every gate."""
    safe = replace(
        spec, region=REGIONS[spec.residency], identity="federated", admin_access="just-in-time",
        egress=tuple(h for h in spec.egress if h in ALLOWED_EGRESS),
        edge="external-waf" if spec.edge == "external-open" else spec.edge, image_signed=True, sbom="code+ai",
        credential_hours=1 if spec.author == "coding-agent" else min(spec.credential_hours, 12),
        ai_budget=spec.ai_budget or 100,
    )
    return replace(safe, monthly_budget=max(safe.monthly_budget, estimate(safe)["total"]))


def estimate(spec: Spec) -> dict:
    """Illustrative monthly cost, attributed to the engagement."""
    lines = {"compute (namespace quota)": 310, "database": 190, "object storage and key": 25, "telemetry": 60}
    if spec.edge != "internal":
        lines["external edge and WAF"] = 45
    lines["AI model spend (capped)"] = spec.ai_budget
    return {"lines": lines, "total": sum(lines.values())}
