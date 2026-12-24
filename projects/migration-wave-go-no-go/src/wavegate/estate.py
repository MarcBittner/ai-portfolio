"""Reads `terraform show -json`, of a plan or of a state, into a flat list of resources."""

import copy
from dataclasses import dataclass, field
from typing import Any

SHARED = "shared"
MAX_RESOURCES = 1500


class BadExport(ValueError):
    pass


@dataclass
class Resource:
    address: str
    type: str
    workload: str
    values: dict[str, Any]
    unknown: Any = None  # what a plan marks as known only after apply

    def pending(self, path: str) -> bool:
        """Whether any value at this path is only known after apply."""
        here = [self.unknown]
        for part in path.split("."):
            here = [x for h in here for x in (h if isinstance(h, list) else [h])]
            if any(h is True for h in here):
                return True
            here = [h.get(part) for h in here if isinstance(h, dict)]
        return any(x is True for h in here for x in (h if isinstance(h, list) else [h]))

    def get(self, path: str) -> Any:
        """Follow a dotted path; Terraform wraps single blocks in a one-item list, which is stepped into."""
        here: Any = self.values
        for part in path.split("."):
            if isinstance(here, list):
                here = here[0] if here else None
            here = here.get(part) if isinstance(here, dict) else None
        return here

    def text(self, path: str) -> str:
        value = self.get(path)
        return value if isinstance(value, str) else ""

    def blocks(self, path: str) -> list[dict]:
        value = self.get(path)
        return [b for b in value if isinstance(b, dict)] if isinstance(value, list) else []

    def strings(self, path: str) -> list[str]:
        value = self.get(path)
        return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []

    def set(self, path: str, value: Any) -> None:
        here: Any = self.values
        *parents, last = path.split(".")
        for part in parents:
            nested = here.get(part)
            if not (isinstance(nested, list) and nested and isinstance(nested[0], dict)):
                here[part] = nested = [{}]
            here = nested[0]
        here[last] = value

    @property
    def project(self) -> str:
        return self.text("project")

    @property
    def name(self) -> str:
        return self.text("name")


@dataclass
class Estate:
    kind: str  # "plan" or "state"
    resources: list[Resource] = field(default_factory=list)

    def of(self, *types: str) -> list[Resource]:
        return [r for r in self.resources if r.type in types]

    def at(self, address: str) -> Resource | None:
        return next((r for r in self.resources if r.address == address), None)

    def copy(self) -> "Estate":
        return copy.deepcopy(self)

    def without(self, workloads: set[str]) -> "Estate":
        return Estate(self.kind, [r for r in self.resources if r.workload not in workloads])

    def only(self, workload: str) -> "Estate":
        return Estate(self.kind, [r for r in self.resources if r.workload in {workload, SHARED}])

    @property
    def workloads(self) -> list[str]:
        return list(dict.fromkeys(r.workload for r in self.resources if r.workload != SHARED))


def workload_of(address: str) -> str:
    if not address.startswith("module."):
        return SHARED
    return address.split(".")[1].split("[")[0].replace("_", "-")


def after_apply(export: dict) -> dict[str, Any]:
    changes = export.get("resource_changes")
    out = {}
    for c in changes if isinstance(changes, list) else []:
        if isinstance(c, dict) and isinstance(c.get("address"), str) and isinstance(c.get("change"), dict):
            out[c["address"]] = c["change"].get("after_unknown")
    return out


def load(export: Any) -> Estate:
    if not isinstance(export, dict):
        raise BadExport("This is not a Terraform export. Expected the JSON object that `terraform show -json` prints.")
    if "planned_values" in export:
        kind, tree = "plan", export["planned_values"]
        if export.get("errored") is True:
            raise BadExport("Terraform marked this plan as errored, so it is incomplete. Fix the plan and export it again.")
    elif "values" in export:
        kind, tree = "state", export["values"]
    elif "lineage" in export or "serial" in export:
        raise BadExport("This is a raw state file. Export it with `terraform show -json` first.")
    else:
        raise BadExport("No planned_values or values found. Use `terraform show -json tfplan`, or `terraform show -json` for the state.")
    root = tree.get("root_module") if isinstance(tree, dict) else None
    if not isinstance(root, dict):
        raise BadExport("The export has no root module, so there is nothing to check.")
    found: list[Resource] = []
    modules = [root]
    unknown = after_apply(export) if kind == "plan" else {}
    while modules:
        module = modules.pop(0)
        resources, children = module.get("resources") or [], module.get("child_modules") or []
        if not isinstance(resources, list) or not isinstance(children, list):
            raise BadExport("A module in the export does not list its resources.")
        for r in resources:
            if not isinstance(r, dict) or not isinstance(r.get("address"), str) or not isinstance(r.get("type"), str):
                raise BadExport("A resource in the export has no address or type.")
            if r.get("mode", "managed") == "managed":
                values = r.get("values")
                found.append(Resource(r["address"], r["type"], workload_of(r["address"]), copy.deepcopy(values) if isinstance(values, dict) else {}, unknown.get(r["address"])))
        modules += [m for m in children if isinstance(m, dict)]
        if len(found) > MAX_RESOURCES:
            raise BadExport(f"More than {MAX_RESOURCES} resources. Export one wave at a time.")
    if not any(r.type.startswith("google_") for r in found):
        raise BadExport("The export holds no Google Cloud resources, so there is nothing to check.")
    return Estate(kind, found)
