"""Holds each step to the policy written for it in infra/template.yaml."""

import re
from fnmatch import fnmatchcase
from pathlib import Path

import yaml

ACCOUNT = {"AWS::Partition": "aws", "Submissions": "submissions"}
DATABASE = "arn:aws:rds:us-east-1:111122223333:cluster:filer-desk"
SECRET = "arn:aws:secretsmanager:us-east-1:111122223333:secret:filer-desk"


class _Loader(yaml.SafeLoader):
    pass


def _tag(loader, suffix, node):
    value = loader.construct_scalar(node)
    if suffix == "Sub":
        return re.sub(r"\$\{([^}]+)\}", lambda m: ACCOUNT[m[1]], value)
    if suffix == "Ref":
        return {"DatabaseArn": DATABASE, "DatabaseSecretArn": SECRET}.get(value, value)
    return f"arn:aws:lambda:us-east-1:111122223333:function:{value.removesuffix('.Arn')}"


_Loader.add_multi_constructor("!", _tag)


def _list(value):
    return value if isinstance(value, list) else [value]


class Policies:
    def __init__(self, template: Path):
        resources = yaml.load(template.read_text(), Loader=_Loader)["Resources"]
        self.statements = {}
        self.handlers = {}
        for name, resource in resources.items():
            if resource["Type"] != "AWS::Serverless::Function":
                continue
            self.handlers[name] = resource["Properties"]["Handler"]
            self.statements[name] = [s for p in resource["Properties"]["Policies"] for s in _list(p["Statement"])]
            for statement in self.statements[name]:
                if extra := set(statement) - {"Effect", "Action", "Resource"}:
                    raise ValueError(f"{name}: this desk cannot hold a step to {sorted(extra)}")

    def allows(self, function: str, action: str, resource: str) -> bool:
        allowed = False
        for s in self.statements.get(function, []):
            action_fits = any(fnmatchcase(action.lower(), a.lower()) for a in _list(s["Action"]))
            if action_fits and any(fnmatchcase(resource, r) for r in _list(s["Resource"])):
                if s["Effect"] == "Deny":
                    return False
                allowed = True
        return allowed

    def table(self) -> list[dict]:
        return [
            {
                "function": name,
                "allow": [
                    {"action": a, "on": _short(r)} for s in statements for a in _list(s["Action"]) for r in _list(s["Resource"])
                ],
            }
            for name, statements in self.statements.items()
        ]


def _short(arn: str) -> str:
    return "the database" if arn == DATABASE else "the database login" if arn == SECRET else arn.split(":::")[-1]
