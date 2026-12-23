"""Agent policies are Kubernetes custom resources (deploy/crd.yaml), read from POLICY_DIR."""
import os
from dataclasses import dataclass
from pathlib import Path

import yaml

WRITE_TOOLS = ("restart_service", "scale_service", "rollback_release")
READ_TOOLS = ("list_services", "get_service_health", "read_logs", "get_runbook")


@dataclass(frozen=True)
class Policy:
    identity: str
    purpose: str
    tools: tuple[str, ...]
    environments: tuple[str, ...]
    approval_in: tuple[str, ...]
    min_replicas: int
    max_replicas: int
    max_calls: int


def parse(doc: dict) -> Policy:
    if doc.get("kind") != "AgentPolicy":
        raise ValueError("not an AgentPolicy")
    spec = doc["spec"]
    unknown = set(spec["tools"]) - set(READ_TOOLS + WRITE_TOOLS)
    if unknown:
        raise ValueError(f"unknown tools: {sorted(unknown)}")
    return Policy(doc["metadata"]["name"], spec["purpose"], tuple(spec["tools"]),
                  tuple(spec.get("writeEnvironments", [])), tuple(spec.get("approvalRequiredIn", [])),
                  spec.get("minReplicas", 1), spec.get("maxReplicas", 1), spec["maxCallsPerRun"])


def load(directory: str | None = None) -> dict[str, Policy]:
    root = Path(directory or os.environ.get("POLICY_DIR") or Path(__file__).parents[2] / "deploy" / "policies")
    found = [parse(yaml.safe_load(p.read_text())) for p in sorted(root.glob("*.yaml"))]
    if not found:
        raise RuntimeError(f"no agent policies in {root}")
    return {p.identity: p for p in found}
