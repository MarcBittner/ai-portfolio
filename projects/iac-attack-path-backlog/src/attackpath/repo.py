"""A parsed Terraform repo: resources by address, and the lookups the checks share."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .hcl import Block, HclError, parse

SAMPLES = Path(__file__).parent / "samples"
SENSITIVE = {"phi": 10, "pii": 7}
ADMIN_PORTS = (22, 3389)
DB_PORTS = (5432, 3306)
REF = re.compile(r"\b(aws_\w+)\.([\w\-]+)")


class Repo:
    def __init__(self, files: dict[str, str]):
        self.files = files
        self.resources: dict[str, Block] = {}
        for name, text in sorted(files.items()):
            for block in parse(text, name):
                if block.type == "resource" and len(block.labels) == 2:
                    address = ".".join(block.labels)
                    if address in self.resources:
                        raise HclError(f"{name}: duplicate resource {address}")
                    self.resources[address] = block
        if not self.resources:
            raise HclError("no aws resource blocks found")

    def of(self, type_: str) -> list[tuple[str, Block]]:
        return [(a, b) for a, b in self.resources.items() if b.labels[0] == type_]

    def refs(self, value) -> list[str]:
        """Addresses of resources in this repo that a value mentions."""
        text = json.dumps(value, default=str) if not isinstance(value, str) else value
        found = (f"{t}.{n}" for t, n in REF.findall(text))
        return list(dict.fromkeys(a for a in found if a in self.resources))

    def data_class(self, address: str) -> str:
        tags = self.resources[address].attrs.get("tags")
        value = str(tags.get("data_class", "")).lower() if isinstance(tags, dict) else ""
        return value if value in SENSITIVE else ""

    def sensitive(self) -> list[str]:
        return [a for a in self.resources if self.data_class(a)]

    def ingress(self, group: str) -> list[Block]:
        return self.resources[group].children("ingress")

    def open_ports(self, group: str, ports: tuple[int, ...]) -> list[int]:
        hit = set()
        for rule in self.ingress(group):
            if "0.0.0.0/0" not in (rule.attrs.get("cidr_blocks") or []):
                continue
            low, high = rule.attrs.get("from_port", 0), rule.attrs.get("to_port", 65535)
            if str(rule.attrs.get("protocol")) == "-1":
                low, high = 0, 65535
            if isinstance(low, int) and isinstance(high, int):
                hit.update(p for p in ports if low <= p <= high)
        return sorted(hit)

    def groups_of(self, address: str) -> list[str]:
        attrs = self.resources[address].attrs
        value = [attrs.get("vpc_security_group_ids"), attrs.get("security_groups")]
        config = self.resources[address].child("vpc_config")
        if config:
            value.append(config.attrs.get("security_group_ids"))
        return [r for r in self.refs(value) if r.startswith("aws_security_group.")]

    def role_of(self, address: str) -> str:
        attrs = self.resources[address].attrs
        for ref in self.refs([attrs.get("role"), attrs.get("iam_instance_profile")]):
            if ref.startswith("aws_iam_role."):
                return ref
            if ref.startswith("aws_iam_instance_profile."):
                inner = self.refs(self.resources[ref].attrs.get("role"))
                if inner:
                    return inner[0]
        return ""

    def statements(self, role: str) -> list[tuple[str, dict]]:
        """(policy address, statement) for every Allow statement attached inline to a role."""
        out = []
        for address, block in self.of("aws_iam_role_policy"):
            if role not in self.refs(block.attrs.get("role")):
                continue
            policy = block.attrs.get("policy")
            if isinstance(policy, str):
                try:
                    policy = json.loads(policy)
                except ValueError:
                    continue
            statements = policy.get("Statement", []) if isinstance(policy, dict) else []
            out += [(address, s) for s in statements if isinstance(s, dict) and s.get("Effect") == "Allow"]
        return out

    def db_passwords(self, compute: str) -> list[str]:
        """Databases whose password sits in a workload's environment or start-up script."""
        env = self.resources[compute].child("environment")
        plain = [env.attrs.get("variables") if env else None, self.resources[compute].attrs.get("user_data")]
        if "password" not in str(plain).lower():
            return []
        return [r for r in self.refs(plain) if r.startswith("aws_db_instance.")]

    def calls_a_model(self, address: str) -> bool:
        env = self.resources[address].child("environment")
        variables = env.attrs.get("variables") if env else None
        return isinstance(variables, dict) and "MODEL_ID" in variables


def as_list(value) -> list:
    return value if isinstance(value, list) else [value]


def load_sample(name: str) -> dict[str, str]:
    folder = SAMPLES / name
    return {p.name: p.read_text() for p in sorted(folder.glob("*.tf"))}
