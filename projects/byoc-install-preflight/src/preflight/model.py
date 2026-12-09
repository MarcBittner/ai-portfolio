"""The customer account document, the install request and the compatibility matrix the checks run against."""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass

import yaml

MAX_BYTES = 100_000
CONTROL_PLANE = "2.8"
RELEASES = {"2.6": ("1.26", "1.29"), "2.7": ("1.27", "1.30"), "2.8": ("1.28", "1.31")}
SUPPORTED_REGIONS = ["us-east-1", "us-east-2", "us-west-2", "eu-west-1", "eu-central-1", "ap-southeast-2"]
SKEW_MINORS = 1
REQUIRED_ACTIONS = ["eks:CreateCluster", "eks:CreateNodegroup", "iam:CreateRole", "iam:CreateOpenIDConnectProvider", "iam:PassRole", "kms:CreateKey", "ec2:CreateSecurityGroup"]
REQUIRED_EGRESS = [("public.ecr.aws", "container images"), ("sts.{region}.amazonaws.com", "workload identity tokens"), ("control.vendor.example", "link to the control plane")]
MTLS_DOMAINS = {"control.vendor.example"}
REQUIRED_ENDPOINTS = ["sts", "ecr.api", "ecr.dkr", "s3"]


class PreflightError(ValueError):
    pass


@dataclass
class Doc:
    raw: dict

    @property
    def install(self) -> dict:
        return self.raw["install"]

    @property
    def account(self) -> dict:
        return self.raw["account"]


def _need(cond: bool, msg: str) -> None:
    if not cond:
        raise PreflightError(msg)


def minor(version: object) -> int:
    parts = str(version).split(".")
    _need(len(parts) == 2 and all(p.isdigit() for p in parts), f"bad version {version!r}, expected N.NN")
    return int(parts[0]) * 100 + int(parts[1])


def parse(text: str) -> Doc:
    if len(text) > MAX_BYTES:
        raise PreflightError("document too large")
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise PreflightError(f"not valid YAML: {str(exc).splitlines()[0]}") from exc
    _need(isinstance(raw, dict), "document must be a mapping")
    for key in ("install", "account"):
        _need(isinstance(raw.get(key), dict), f"{key} must be a mapping")
    i, a = raw["install"], raw["account"]
    _need(isinstance(i.get("region"), str) and i["region"], "install.region is required")
    _need(isinstance(i.get("installer_role"), str) and i["installer_role"], "install.installer_role is required")
    minor(i.get("release"))
    minor(i.get("k8s_version"))
    for key, typ in (("scps", list), ("network", dict), ("egress_proxy", dict), ("trust", dict)):
        a.setdefault(key, typ())
        _need(isinstance(a[key], typ), f"account.{key} must be a {'list' if typ is list else 'mapping'}")
    for s in a["scps"]:
        _need(isinstance(s, dict) and s.get("sid"), "every SCP statement needs a sid")
        _need(isinstance(s.get("deny_actions", []), list) and isinstance(s.get("except_roles", []), list) and isinstance(s.get("deny_outside_regions", []), list), f"SCP {s.get('sid')}: lists expected")
    raw.setdefault("customer", "customer")
    raw.setdefault("title", "install preflight")
    return Doc(raw)


def glob(pattern: str, value: str) -> bool:
    return fnmatch.fnmatchcase(value.lower(), pattern.lower())


def dump(obj: object) -> str:
    return yaml.safe_dump(obj, sort_keys=False, default_flow_style=False)
