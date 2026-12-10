"""A model of one cloud account shared by many engagements: apply, destroy, then an independent scan."""

from __future__ import annotations

import hashlib
import json

from . import gates
from .spec import Spec, estimate

NEIGHBOURS = ("northwind", "meridian")
# (kind, name template, module version). Order is dependency order; teardown runs it backwards.
MODULES = (
    ("kms-key", "key/{e}", "kms@2.1.0"),
    ("identity", "workload-identity/{e}", "identity@3.4.1"),
    ("namespace", "k8s-namespace/{e}", "namespace@1.9.0"),
    ("network-policy", "netpol/{e}-default-deny", "network@2.7.2"),
    ("database", "postgres/{e}", "database@4.0.3"),
    ("bucket", "bucket/{e}-artifacts", "storage@1.5.0"),
    ("dns", "dns/{e}.apps.internal", "edge@2.2.0"),
    ("alerts", "slo-and-alerts/{e}", "telemetry@1.3.4"),
)
# Things a provider or controller creates on its own. The infrastructure state never lists them,
# which is why "destroy succeeded" proves nothing.
SIDE_EFFECTS = (
    ("volume", "volume/pvc-{e}-0", "left by the cluster when a stateful set is deleted"),
    ("snapshot", "snapshot/{e}-final", "taken automatically when the database is deleted"),
    ("log-group", "log-group/{e}/app", "recreated by a pod that logged while shutting down"),
)


class CloudError(ValueError):
    pass


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def resources_for(name: str) -> list[dict]:
    return [{"name": tmpl.format(e=name), "kind": kind, "module": module, "tag": name} for kind, tmpl, module in MODULES]


class Cloud:
    def __init__(self) -> None:
        self.inventory: list[dict] = [r for n in NEIGHBOURS for r in resources_for(n)]
        self.state: dict[str, list[str]] = {n: [r["name"] for r in resources_for(n)] for n in NEIGHBOURS}
        self.specs: dict[str, Spec] = {}
        self.audit: list[dict] = []
        self.model_calls = 0

    def record(self, event: str, detail: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else ""
        entry = {"n": len(self.audit) + 1, "event": event, "detail": detail}
        self.audit.append({**entry, "hash": digest([prev, entry])[:16]})

    def neighbour_fingerprint(self, name: str) -> str:
        return digest(sorted(r["name"] for r in self.inventory if r["tag"] in NEIGHBOURS and r["tag"] != name))[:16]

    def merge(self, spec: Spec) -> dict:
        name = spec.engagement
        results = gates.run(spec)
        failed = [g["id"] for g in results if not g["passed"]]
        if failed:
            self.record("merge refused", f"{name}: {', '.join(failed)} failed")
            raise CloudError(f"merge is blocked: {', '.join(failed)} failed")
        if name in self.state:
            raise CloudError("this engagement already has an environment")
        if len(self.state) >= 8:
            raise CloudError("environment limit reached: delete one first")
        made = resources_for(name)
        self.inventory += made
        self.state[name] = [r["name"] for r in made]
        self.specs[name] = spec
        self.record("merged", f"{name}: all {len(results)} gates passed, {len(made)} resources created from versioned modules")
        return {"resources": made, "probes": self.probes(name), "cost": estimate(spec)}

    def probes(self, name: str) -> list[dict]:
        """Each 'cannot' has a matching 'can', so a platform that denies everything also fails."""
        own = {r["kind"] for r in self.inventory if r["tag"] == name}
        other = NEIGHBOURS[0]
        isolated = "network-policy" in own and "identity" in own
        return [
            {"test": f"reads its own bucket/{name}-artifacts", "expected": "allowed", "got": "allowed" if "bucket" in own else "denied"},
            {"test": f"reads neighbour bucket/{other}-artifacts", "expected": "denied", "got": "denied" if isolated else "allowed"},
            {"test": f"connects to its own postgres/{name}", "expected": "allowed", "got": "allowed" if "database" in own else "denied"},
            {"test": f"connects to neighbour postgres/{other}", "expected": "denied", "got": "denied" if isolated else "allowed"},
            {"test": "calls a host that is not on the allow list", "expected": "denied", "got": "denied" if isolated else "allowed"},
        ]

    def destroy(self, name: str, leftovers: bool = False) -> dict:
        if name not in self.specs:
            raise CloudError("no environment of yours by that name")
        before = self.neighbour_fingerprint(name)
        managed = self.state.pop(name)
        self.specs.pop(name)
        self.inventory = [r for r in self.inventory if r["name"] not in managed]
        if leftovers:
            self.inventory += [{"name": tmpl.format(e=name), "kind": kind, "module": "none", "tag": "", "why": why}
                               for kind, tmpl, why in SIDE_EFFECTS]
        self.record("destroyed", f"{name}: {len(managed)} resources removed in reverse dependency order; destroy reported success")
        return {"steps": managed[::-1], "proof": self.prove(name, before)}

    def orphans(self, name: str) -> list[dict]:
        """Scan the account itself, by tag and by name, never the infrastructure state."""
        marks = (f"/{name}", f"-{name}-", f"/{name}-", f"/{name}.")
        return [r for r in self.inventory if r["tag"] == name or any(m in r["name"] for m in marks)]

    def prove(self, name: str, neighbours_before: str | None = None) -> dict:
        if name in self.state:
            raise CloudError("the environment still exists")
        left = self.orphans(name)
        now = self.neighbour_fingerprint(name)
        checks = [
            {"check": "infrastructure state has no entry", "passed": name not in self.state},
            {"check": "account scan by tag and name finds nothing", "passed": not left},
            {"check": "workload identity no longer exists", "passed": not any(r["kind"] == "identity" for r in left)},
            {"check": "neighbouring engagements are unchanged", "passed": neighbours_before in (None, now)},
        ]
        passed = all(c["passed"] for c in checks)
        body = {"engagement": name, "checks": checks, "left": left, "neighbours": now, "passed": passed}
        self.record("teardown proven" if passed else "teardown NOT proven",
                    f"{name}: nothing left" if passed else f"{name}: {len(left)} resources still exist")
        return {**body, "receipt": digest([body, self.audit[-1]["hash"]])[:32] if passed else ""}

    def clean(self, name: str) -> dict:
        if name in self.state or name in NEIGHBOURS:
            raise CloudError("refusing to delete resources of a live environment")
        left = self.orphans(name)
        gone = {r["name"] for r in left}
        self.inventory = [r for r in self.inventory if r["name"] not in gone]
        self.record("leftovers removed", f"{name}: {', '.join(sorted(gone)) or 'none'}")
        return {"proof": self.prove(name)}

    def view(self) -> dict:
        names = list(self.state)
        return {"environments": [{"name": n, "resources": len(self.state[n]), "yours": n in self.specs} for n in names],
                "audit": self.audit[::-1][:20]}
