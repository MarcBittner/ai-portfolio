"""Deterministic checks. Each failed check names the cause the fix table keys on."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass

from . import iam


@dataclass
class Check:
    id: str
    title: str
    resource: str
    ok: bool
    detail: str
    cause: str = ""

    def as_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "resource": self.resource, "ok": self.ok, "detail": self.detail, "cause": "" if self.ok else self.cause}


def _in(cidr: str, ip: str) -> bool:
    return ipaddress.ip_address(ip.split("/")[0]) in ipaddress.ip_network(cidr, strict=False)


def nacl_verdict(rules: list[dict], egress: bool, port: int, ip: str) -> tuple[bool, int | None]:
    for r in sorted((r for r in rules if r["egress"] == egress), key=lambda r: r["num"]):
        if r["proto"] in ("-1", "tcp") and r["from"] <= port <= r["to"] and _in(r["cidr"], ip):
            return r["action"] == "allow", r["num"]
    return False, None


def sg_allows(sgs: dict, ids: list[str], egress: bool, port: int, ip: str) -> str:
    for sid in ids:
        for r in sgs[sid]["egress" if egress else "ingress"]:
            cidr = r["cidr"]
            if r["from"] <= port <= r["to"] and (cidr == "pl-s3" or _in(cidr, ip)):
                return sid
    return ""


def ssh_checks(a: dict, t: dict) -> list[Check]:
    iid, port, src = t["instance"], t["port"], t["src"]
    inst = a["instances"][iid]
    sub = a["subnets"][inst["subnet"]]
    rtb = a["route_tables"][sub["route_table"]]
    out = [Check("public_ip", f"{iid} has a public IPv4 address", iid, inst["public_ip"],
                 "has one" if inst["public_ip"] else "no public or Elastic IP is associated", "no_public_ip")]
    igw = any(r["dest"] == "0.0.0.0/0" and r["target"].startswith("igw-") for r in rtb["routes"])
    out.append(Check("igw_route", f"Route table {sub['route_table']} sends 0.0.0.0/0 to an internet gateway", sub["route_table"], igw,
                     "default route to the internet gateway present" if igw else "no 0.0.0.0/0 route to an internet gateway", "no_igw_route"))
    nrules = a["nacls"][sub["nacl"]]["rules"]
    inb, num = nacl_verdict(nrules, False, port, src)
    out.append(Check("nacl_in", f"Network ACL {sub['nacl']} allows inbound tcp/{port} from {src}", sub["nacl"], inb,
                     f"rule {num} allows" if inb else (f"rule {num} denies" if num else "no matching rule, implicit deny"), "nacl_deny"))
    sg = sg_allows(a["security_groups"], inst["sgs"], False, port, src)
    wide = any(r["from"] <= port <= r["to"] and r["cidr"] != "0.0.0.0/0" for s in inst["sgs"] for r in a["security_groups"][s]["ingress"])
    out.append(Check("sg_in", f"A security group on {iid} allows tcp/{port} from {src}", inst["sgs"][0], bool(sg),
                     f"{sg} allows" if sg else ("a tcp/22 rule exists but for a different source range" if wide else "no inbound rule for the port"),
                     "sg_wrong_cidr" if wide else "sg_no_ingress"))
    return out


def s3_iam_checks(a: dict, t: dict) -> list[Check]:
    bucket, role, action = t["bucket"], a["roles"][t["role"]], t["action"]
    barn = f"arn:aws:s3:::{bucket}"
    oarn = f"{barn}/{t['key']}"
    inst = a["instances"][t["instance"]]
    vpce = ""
    for eid, e in a["endpoints"].items():
        if e["service"] == "s3" and inst["subnet"] and a["subnets"][inst["subnet"]]["route_table"] in e["route_tables"]:
            vpce = eid
    ctx = {"aws:SourceVpce": vpce} if vpce else {}
    ds = iam.evaluate(role, a["buckets"][bucket]["policy"], action, oarn, ctx)
    deny = [d for d in ds if d.layer == "explicit_deny"]
    bound = next((d for d in ds if d.layer == "boundary"), None)
    ident = next(d for d in ds if d.layer == "identity")
    cause = ""
    if not ident.allowed:
        cause = {"object_arn": "policy_missing_object_arn", "action": "wrong_action"}.get(iam.near_miss(role, action, barn, oarn), "wrong_action")
    out = [Check("identity", f"Role {t['role']} is allowed {action} on the object", t["role"], ident.allowed, ident.reason, cause),
           Check("boundary", f"Permission boundary on {t['role']} allows {action}", t["role"], bound.allowed if bound else True,
                 bound.reason if bound else "no permission boundary set", "boundary_blocks"),
           Check("bucket_policy", f"Bucket policy on {bucket} has no matching Deny", bucket, not deny,
                 deny[0].reason + (f" (request came through {vpce})" if vpce else " (request did not come through a VPC endpoint)") if deny else "no deny applies",
                 "stale_vpce_deny")]
    return out


def private_path_checks(a: dict, t: dict) -> list[Check]:
    inst = a["instances"][t["instance"]]
    sub = a["subnets"][inst["subnet"]]
    rtb = sub["route_table"]
    eps = {k: e for k, e in a["endpoints"].items() if e["service"] == "s3" and e["vpc"] == sub["vpc"]}
    assoc = [k for k, e in eps.items() if rtb in e["route_tables"]]
    nat = any(r["target"].startswith("nat-") for r in a["route_tables"][rtb]["routes"])
    path_ok = bool(assoc) or nat
    if eps and not assoc:
        why, cause = f"endpoint {next(iter(eps))} exists but route table {rtb} is not associated with it", "endpoint_not_associated"
    elif not path_ok:
        why, cause = f"route table {rtb} has no S3 endpoint and no NAT route", "no_endpoint_no_nat"
    else:
        why, cause = (f"S3 reachable through {assoc[0]}" if assoc else "reachable through NAT"), ""
    sg = sg_allows(a["security_groups"], inst["sgs"], True, 443, "52.216.0.1")
    out = [Check("s3_path", f"Route table {rtb} has a path to S3 (gateway endpoint or NAT)", rtb, path_ok, why, cause),
           Check("sg_out", f"A security group on {t['instance']} allows outbound tcp/443", inst["sgs"][0], bool(sg),
                 f"{sg} allows" if sg else "outbound rules do not include tcp/443", "sg_egress_blocked")]
    pol_ok, pol_why = True, "no endpoint policy restricts S3"
    if assoc and eps[assoc[0]]["policy"]:
        oarn = f"arn:aws:s3:::{t['bucket']}/{t['key']}"
        pol_ok = any(s["Effect"] == "Allow" and iam._applies(s, t["action"], oarn, {}) for s in eps[assoc[0]]["policy"]["Statement"])
        pol_why = "endpoint policy allows the bucket" if pol_ok else f"endpoint policy on {assoc[0]} does not list bucket {t['bucket']}"
    out.append(Check("endpoint_policy", f"Endpoint policy allows {t['bucket']}", assoc[0] if assoc else rtb, pol_ok, pol_why, "endpoint_policy_restrictive"))
    return out


def public_checks(a: dict, t: dict) -> list[Check]:
    b = a["buckets"][t["bucket"]]
    bpa = b["bpa"]
    pol_public = any(s["Effect"] == "Allow" and s.get("Principal") == "*" and not s.get("Condition") for s in (b["policy"] or {}).get("Statement", []))
    pol_exposed = pol_public and not bpa["restrict_public_buckets"]
    acl_exposed = b["acl"] == "public-read" and not bpa["ignore_public_acls"]
    cause_pol = "partial_bpa" if (any(bpa.values()) and pol_exposed) else "policy_public_bpa_off"
    return [Check("policy_exposure", f"Bucket policy on {t['bucket']} does not expose objects to the internet", t["bucket"], not pol_exposed,
                  "public Allow statement is neutralised by Block Public Access" if pol_public and not pol_exposed else
                  ("a statement allows Principal * and restrict_public_buckets is off" if pol_exposed else "no public statement"), cause_pol),
            Check("acl_exposure", f"Bucket ACL on {t['bucket']} does not expose objects to the internet", t["bucket"], not acl_exposed,
                  "ACL is public-read and ignore_public_acls is off" if acl_exposed else "ACL is private or ignored", "acl_public_bpa_off")]


RUN = {"ssh_unreachable": ssh_checks, "s3_access_denied": s3_iam_checks, "private_s3_path": private_path_checks, "public_bucket_audit": public_checks}


def run(kind: str, a: dict, t: dict) -> list[Check]:
    checks = RUN[kind](a, t)
    if kind == "private_s3_path":
        checks += [c for c in s3_iam_checks(a, t) if c.id == "identity"]
    return checks
