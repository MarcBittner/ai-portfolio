"""The organization map: what a CloudTrail record cannot say about itself."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field, ValidationError, model_validator

from .policy import Policy, PolicyError, load_json, parse_policy


class Node(BaseModel):
    id: str
    name: str
    parent: str | None = None
    kind: str = Field(pattern="^(root|ou|account)$")
    policies: list[str] = []


class Endpoint(BaseModel):
    vpc: str
    account: str


class Network(BaseModel):
    name: str


class Role(BaseModel):
    used_by_service: str | None = None
    tags: dict[str, str] = {}


class Workload(BaseModel):
    name: str
    owner: str
    caller: str
    account: str
    every_hours: float = Field(gt=0)
    data: str = ""
    on_failure: str = Field(pattern="^(pages|silent)$")
    note: str = ""


class Case(BaseModel):
    name: str
    account: str
    records: list[dict[str, Any]] = Field(min_length=1, max_length=5)
    why: str = ""


class Org(BaseModel):
    id: str
    partition: str = Field(pattern="^aws(-[a-z-]+)?$")
    management: str
    nodes: list[Node] = Field(min_length=1, max_length=2000)
    policies: dict[str, dict[str, Any]] = {}
    vpcs: dict[str, Network] = {}
    endpoints: dict[str, Endpoint] = {}
    roles: dict[str, Role] = {}
    resource_owners: dict[str, str] = {}
    workloads: list[Workload] = Field(default=[], max_length=200)
    must_not_work: list[Case] = Field(default=[], max_length=30)
    must_work: list[Case] = Field(default=[], max_length=30)

    @model_validator(mode="after")
    def _tree(self) -> Org:
        by_id = {n.id: n for n in self.nodes}
        if len(by_id) != len(self.nodes):
            raise ValueError("two nodes share an id")
        for n in self.nodes:
            seen, at = set(), n
            while at.parent:
                if at.id in seen or at.parent not in by_id:
                    raise ValueError(f"{at.id} has no path to the root")
                seen.add(at.id)
                at = by_id[at.parent]
            missing = [p for p in n.policies if p not in self.policies]
            if missing:
                raise ValueError(f"{n.id} has policy {missing[0]} attached, which is not listed under policies")
        for w in [*self.workloads, *self.must_work, *self.must_not_work]:
            if w.account not in by_id:
                raise ValueError(f"{w.name} names account {w.account}, which is not among the nodes")
        return self

    def node(self, node_id: str) -> Node | None:
        return next((n for n in self.nodes if n.id == node_id), None)

    def path(self, account: str) -> list[Node]:
        out, at = [], self.node(account)
        while at:
            out.append(at)
            at = self.node(at.parent) if at.parent else None
        return out[::-1]

    def under(self, account: str, target: str) -> bool:
        return any(n.id == target for n in self.path(account))

    def parsed_policies(self) -> dict[str, Policy]:
        return {name: parse_policy(json.dumps(doc), name) for name, doc in self.policies.items()}

    def is_account(self, account: str | None) -> bool:
        n = self.node(account) if account else None
        return n is not None and n.kind == "account"


def parse_org(text: str) -> Org:
    try:
        org = Org.model_validate(load_json(text, "The organization map"))
    except ValidationError as e:
        first = e.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        raise PolicyError(f"The organization map: {where + ': ' if where else ''}{first['msg']}") from None
    try:
        org.parsed_policies()
    except PolicyError as e:
        raise PolicyError(f"The organization map, attached policies: {e}") from None
    return org
