"""Synthetic AWS account and the seeded scenarios. Ids come from the seed, so nothing can be memorised."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

KINDS = ["ssh_unreachable", "s3_access_denied", "private_s3_path", "public_bucket_audit"]

FAULTS: dict[str, list[str | None]] = {
    "ssh_unreachable": ["sg_wrong_cidr", "no_igw_route", "nacl_deny", "no_public_ip", "sg_no_ingress", None],
    "s3_access_denied": ["policy_missing_object_arn", "stale_vpce_deny", "boundary_blocks", "wrong_action", None],
    "private_s3_path": ["endpoint_not_associated", "endpoint_policy_restrictive", "sg_egress_blocked", "no_endpoint_no_nat", None],
    "public_bucket_audit": ["policy_public_bpa_off", "acl_public_bpa_off", "partial_bpa", None],
}

TITLES = {
    "ssh_unreachable": "SSH to a web server times out",
    "s3_access_denied": "An application role gets AccessDenied on a bucket",
    "private_s3_path": "A private instance cannot reach S3",
    "public_bucket_audit": "Audit: is this bucket readable by the internet?",
}


@dataclass
class Scenario:
    id: str
    kind: str
    title: str
    symptom: str
    account: dict
    task: dict
    fault: str | None
    notes: list[str] = field(default_factory=list)


def _id(rng: random.Random, prefix: str) -> str:
    return f"{prefix}-{rng.getrandbits(32):08x}"


def _base(rng: random.Random) -> dict:
    x = rng.randrange(10, 200)
    vpc, igw = _id(rng, "vpc"), _id(rng, "igw")
    pub, prv = _id(rng, "subnet"), _id(rng, "subnet")
    rpub, rprv, acl = _id(rng, "rtb"), _id(rng, "rtb"), _id(rng, "acl")
    allow_all = [{"num": 100, "egress": e, "proto": "-1", "from": 0, "to": 65535, "cidr": "0.0.0.0/0", "action": "allow"} for e in (False, True)]
    a = {
        "region": "us-east-1",
        "vpcs": {vpc: {"cidr": f"10.{x}.0.0/16"}},
        "igw": {igw: {"vpc": vpc}},
        "subnets": {
            pub: {"vpc": vpc, "cidr": f"10.{x}.1.0/24", "route_table": rpub, "nacl": acl, "name": "web-public-a"},
            prv: {"vpc": vpc, "cidr": f"10.{x}.2.0/24", "route_table": rprv, "nacl": acl, "name": "app-private-a"},
        },
        "route_tables": {
            rpub: {"vpc": vpc, "name": "public", "routes": [{"dest": f"10.{x}.0.0/16", "target": "local"}, {"dest": "0.0.0.0/0", "target": igw}]},
            rprv: {"vpc": vpc, "name": "private", "routes": [{"dest": f"10.{x}.0.0/16", "target": "local"}]},
        },
        "nacls": {acl: {"rules": allow_all}},
        "security_groups": {},
        "instances": {},
        "endpoints": {},
        "nat": {},
        "buckets": {},
        "roles": {},
    }
    for name in ("batch", "metrics"):
        sg = _id(rng, "sg")
        a["security_groups"][sg] = {"vpc": vpc, "name": f"{name}-internal",
                                    "ingress": [{"proto": "tcp", "from": 9100, "to": 9100, "cidr": f"10.{x}.0.0/16"}],
                                    "egress": [{"proto": "-1", "from": 0, "to": 65535, "cidr": "0.0.0.0/0"}]}
    a["buckets"][f"corp-logs-{rng.getrandbits(24):06x}"] = _bucket()
    return a


def _bucket() -> dict:
    return {"policy": None, "acl": "private", "bpa": {"block_public_acls": True, "ignore_public_acls": True, "block_public_policy": True, "restrict_public_buckets": True}}


def _first(d: dict, key: str | None = None) -> str:
    return next(iter(d))


def _web_instance(rng: random.Random, a: dict, sg_ingress: list[dict], public: bool = True) -> tuple[str, str]:
    pub = _first(a["subnets"])
    vpc = a["subnets"][pub]["vpc"]
    sg, iid = _id(rng, "sg"), _id(rng, "i")
    a["security_groups"][sg] = {"vpc": vpc, "name": "web-ssh", "ingress": sg_ingress,
                                "egress": [{"proto": "-1", "from": 0, "to": 65535, "cidr": "0.0.0.0/0"}]}
    a["instances"][iid] = {"name": "web-01", "subnet": pub, "sgs": [sg], "public_ip": public, "profile": None}
    return iid, sg


def _ssh(rng: random.Random, fault: str | None) -> tuple[dict, dict]:
    a = _base(rng)
    src = f"203.0.113.{rng.randrange(2, 250)}/32"
    ingress = [{"proto": "tcp", "from": 22, "to": 22, "cidr": src}, {"proto": "tcp", "from": 443, "to": 443, "cidr": "0.0.0.0/0"}]
    if fault == "sg_wrong_cidr":
        ingress[0]["cidr"] = f"198.51.100.{rng.randrange(0, 4) * 64}/26"
    if fault == "sg_no_ingress":
        ingress = ingress[1:]
    iid, _ = _web_instance(rng, a, ingress, public=fault != "no_public_ip")
    pub = a["instances"][iid]["subnet"]
    if fault == "no_igw_route":
        rt = a["route_tables"][a["subnets"][pub]["route_table"]]
        rt["routes"] = [r for r in rt["routes"] if r["dest"] != "0.0.0.0/0"]
    if fault == "nacl_deny":
        a["nacls"][a["subnets"][pub]["nacl"]]["rules"].append(
            {"num": 90, "egress": False, "proto": "tcp", "from": 22, "to": 22, "cidr": "0.0.0.0/0", "action": "deny"})
    return a, {"instance": iid, "src": src, "port": 22}


def _bucket_arn(name: str) -> str:
    return f"arn:aws:s3:::{name}"


def _app_role(rng: random.Random, a: dict, bucket: str, fault: str | None) -> str:
    role = f"app-{rng.choice(['ingest', 'report', 'export'])}-role"
    arn = _bucket_arn(bucket)
    stmt = {"Sid": "ReadData", "Effect": "Allow", "Action": ["s3:GetObject", "s3:ListBucket"], "Resource": [arn, arn + "/*"]}
    if fault == "policy_missing_object_arn":
        stmt["Resource"] = [arn]
    if fault == "wrong_action":
        stmt["Action"] = ["s3:ListBucket", "s3:PutObject"]
    a["roles"][role] = {"policies": {"app-data-access": {"Statement": [stmt]}}, "boundary": None}
    if fault == "boundary_blocks":
        a["roles"][role]["boundary"] = {"Statement": [{"Sid": "Limit", "Effect": "Allow", "Action": ["s3:ListBucket", "logs:*"], "Resource": "*"}]}
    return role


def _s3_access(rng: random.Random, fault: str | None) -> tuple[dict, dict]:
    a = _base(rng)
    bucket = f"orders-data-{rng.getrandbits(24):06x}"
    a["buckets"][bucket] = _bucket()
    role = _app_role(rng, a, bucket, fault)
    prv = list(a["subnets"])[1]
    vpc = a["subnets"][prv]["vpc"]
    vpce = _id(rng, "vpce")
    a["endpoints"][vpce] = {"vpc": vpc, "service": "s3", "type": "Gateway", "route_tables": [a["subnets"][prv]["route_table"]], "policy": None}
    stale = _id(rng, "vpce") if fault == "stale_vpce_deny" else vpce
    a["buckets"][bucket]["policy"] = {"Statement": [{
        "Sid": "OnlyFromVpcEndpoint", "Effect": "Deny", "Principal": "*", "Action": "s3:*",
        "Resource": [_bucket_arn(bucket), _bucket_arn(bucket) + "/*"],
        "Condition": {"StringNotEquals": {"aws:SourceVpce": stale}}}]}
    sg, iid = _id(rng, "sg"), _id(rng, "i")
    a["security_groups"][sg] = {"vpc": vpc, "name": "app-tier", "ingress": [], "egress": [{"proto": "-1", "from": 0, "to": 65535, "cidr": "0.0.0.0/0"}]}
    a["instances"][iid] = {"name": "app-01", "subnet": prv, "sgs": [sg], "public_ip": False, "profile": role}
    return a, {"instance": iid, "role": role, "bucket": bucket, "action": "s3:GetObject", "key": "2026/12/orders.csv"}


def _private_s3(rng: random.Random, fault: str | None) -> tuple[dict, dict]:
    a = _base(rng)
    bucket = f"orders-data-{rng.getrandbits(24):06x}"
    a["buckets"][bucket] = _bucket()
    role = _app_role(rng, a, bucket, None)
    pub, prv = list(a["subnets"])
    vpc = a["subnets"][prv]["vpc"]
    rprv = a["subnets"][prv]["route_table"]
    egress = [{"proto": "tcp", "from": 443, "to": 443, "cidr": "0.0.0.0/0"}]
    if fault == "sg_egress_blocked":
        egress = [{"proto": "tcp", "from": 80, "to": 80, "cidr": "0.0.0.0/0"}]
    sg, iid = _id(rng, "sg"), _id(rng, "i")
    a["security_groups"][sg] = {"vpc": vpc, "name": "app-tier", "ingress": [], "egress": egress}
    a["instances"][iid] = {"name": "app-01", "subnet": prv, "sgs": [sg], "public_ip": False, "profile": role}
    if fault != "no_endpoint_no_nat":
        vpce = _id(rng, "vpce")
        pol = None
        if fault == "endpoint_policy_restrictive":
            pol = {"Statement": [{"Effect": "Allow", "Principal": "*", "Action": "s3:*", "Resource": [_bucket_arn("corp-artifacts"), _bucket_arn("corp-artifacts") + "/*"]}]}
        a["endpoints"][vpce] = {"vpc": vpc, "service": "s3", "type": "Gateway", "policy": pol,
                                "route_tables": [] if fault == "endpoint_not_associated" else [rprv]}
    return a, {"instance": iid, "role": role, "bucket": bucket, "action": "s3:GetObject", "key": "2026/12/orders.csv"}


def _public_bucket(rng: random.Random, fault: str | None) -> tuple[dict, dict]:
    a = _base(rng)
    bucket = f"site-assets-{rng.getrandbits(24):06x}"
    b = _bucket()
    a["buckets"][bucket] = b
    off = {k: False for k in b["bpa"]}
    if fault == "policy_public_bpa_off":
        b["bpa"] = off
        b["policy"] = {"Statement": [{"Sid": "PublicRead", "Effect": "Allow", "Principal": "*", "Action": "s3:GetObject", "Resource": _bucket_arn(bucket) + "/*"}]}
    if fault == "acl_public_bpa_off":
        b["bpa"] = off
        b["acl"] = "public-read"
    if fault == "partial_bpa":
        b["bpa"] = {**b["bpa"], "restrict_public_buckets": False}
        b["policy"] = {"Statement": [{"Sid": "PublicRead", "Effect": "Allow", "Principal": "*", "Action": "s3:GetObject", "Resource": _bucket_arn(bucket) + "/*"}]}
    return a, {"bucket": bucket}


_BUILD = {"ssh_unreachable": _ssh, "s3_access_denied": _s3_access, "private_s3_path": _private_s3, "public_bucket_audit": _public_bucket}


def _symptom(kind: str, a: dict, t: dict) -> str:
    if kind == "ssh_unreachable":
        i = a["instances"][t["instance"]]
        return f"{i['name']} ({t['instance']}) runs in subnet {i['subnet']}. `ssh` from {t['src']} on port {t['port']} hangs until it times out."
    if kind == "s3_access_denied":
        return f"Instance {t['instance']} uses role {t['role']}. Reading s3://{t['bucket']}/{t['key']} returns AccessDenied."
    if kind == "private_s3_path":
        return f"Instance {t['instance']} has no public address. `aws s3 cp` of s3://{t['bucket']}/{t['key']} hangs, then times out."
    return f"A security review asks whether anyone on the internet can read objects in bucket {t['bucket']}."


def build(kind: str, seed: int) -> Scenario:
    faults = FAULTS[kind]
    fault = faults[seed % len(faults)]
    rng = random.Random(f"{kind}:{seed}")
    acct, task = _BUILD[kind](rng, fault)
    return Scenario(f"{kind}-{seed}", kind, TITLES[kind], _symptom(kind, acct, task), acct, task, fault)
