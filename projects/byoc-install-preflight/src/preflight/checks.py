"""One function per check. Each returns a list of findings; an empty list is a pass. Nothing here calls a model."""

from __future__ import annotations

from .model import CONTROL_PLANE, MTLS_DOMAINS, RELEASES, REQUIRED_ACTIONS, REQUIRED_EGRESS, REQUIRED_ENDPOINTS, SKEW_MINORS, SUPPORTED_REGIONS, Doc, glob, minor

CHECKS = {
    "REGION": ("Region allowed by the customer's SCPs and supported by this release", "organizations:ListPolicies"),
    "SCP_ACTION": ("Every install action is allowed by the SCPs", "organizations:ListPolicies"),
    "EGRESS": ("Required domains pass the egress proxy", "ec2:DescribeNetworkAcls"),
    "TLS_INSPECTION": ("The control-plane link is not broken by TLS inspection", "ec2:DescribeNetworkAcls"),
    "PRIVATE_ENDPOINTS": ("Private endpoints exist where there is no NAT", "ec2:DescribeVpcEndpoints"),
    "K8S_VERSION": ("Kubernetes version is inside the release window", "eks:DescribeCluster"),
    "RELEASE_SKEW": ("Release is within the skew limit of the control plane", "sts:GetCallerIdentity"),
    "BOUNDARY": ("Installer roles carry the customer's permission boundary", "iam:GetRole"),
    "STANDING_ACCESS": ("No standing vendor access into the account", "iam:GetRole"),
}


def _f(code: str, title: str, evidence: str, owner: str, fix: str, patch: list[tuple[str, object]]) -> dict:
    return {"code": code, "title": title, "evidence": evidence, "owner": owner, "fix": fix, "patch": patch}


def region(d: Doc) -> list[dict]:
    r = d.install["region"]
    out = []
    for s in d.account["scps"]:
        allowed = s.get("deny_outside_regions")
        if allowed and r not in allowed:
            pick = next((x for x in SUPPORTED_REGIONS if x in allowed), None)
            out.append(_f("REGION", "Region blocked by the customer's SCPs", f"SCP {s['sid']} denies every action outside {', '.join(allowed)}; the install asks for {r}",
                          "install config", f"Install in {pick}, which the SCP allows and this release supports" if pick else "No supported region is allowed; the customer must widen the SCP",
                          [("install.region", pick)] if pick else []))
    if r not in SUPPORTED_REGIONS:
        out.append(_f("REGION", "Region not supported by this release", f"{r} is not in the supported list ({len(SUPPORTED_REGIONS)} regions)", "install config", "Choose a supported region", [("install.region", SUPPORTED_REGIONS[0])]))
    return out


def scp_action(d: Doc) -> list[dict]:
    role, out = d.install["installer_role"], []
    for i, s in enumerate(d.account["scps"]):
        if not s.get("deny_actions") or role in s.get("except_roles", []):
            continue
        hit = [a for a in REQUIRED_ACTIONS if any(glob(p, a) for p in s["deny_actions"])]
        if hit:
            out.append(_f("SCP_ACTION", "SCP denies actions the install needs", f"SCP {s['sid']} denies {', '.join(hit)} to every role except {', '.join(s.get('except_roles', [])) or 'none'}; {len(hit)} of {len(REQUIRED_ACTIONS)} install actions are blocked",
                          "customer action", f"Ask the customer to exempt only the role {role} in {s['sid']}, not to remove the SCP", [(f"account.scps.{i}.except_roles", sorted({*s.get('except_roles', []), role}))]))
    return out


def _allowed(allow: list[str], domain: str) -> bool:
    return any(glob(p, domain) for p in allow)


def egress(d: Doc) -> list[dict]:
    p = d.account["egress_proxy"]
    if not p.get("enabled"):
        return []
    need = [(dom.format(region=d.install["region"]), why) for dom, why in REQUIRED_EGRESS]
    missing = [(dom, why) for dom, why in need if not _allowed(p.get("allowlist", []), dom)]
    if not missing:
        return []
    return [_f("EGRESS", "Egress proxy blocks required domains", f"{len(missing)} of {len(need)} required domains are not on the allowlist: " + "; ".join(f"{m} ({w})" for m, w in missing),
               "customer action", "Ask the customer to add exactly these domains to the proxy allowlist", [("account.egress_proxy.allowlist", sorted({*p.get("allowlist", []), *[m for m, _ in missing]}))])]


def tls_inspection(d: Doc) -> list[dict]:
    p = d.account["egress_proxy"]
    if not (p.get("enabled") and p.get("tls_inspection")) or p.get("custom_ca_trusted"):
        return []
    hit = sorted(m for m in MTLS_DOMAINS if not _allowed(p.get("bypass", []), m))
    if not hit:
        return []
    return [_f("TLS_INSPECTION", "TLS inspection breaks the mutual-TLS link", f"the proxy decrypts traffic and does not bypass {', '.join(hit)}; mutual TLS to the control plane fails at the proxy",
               "customer action", "Ask the customer to bypass inspection for that domain, or to trust our CA in the cluster", [("account.egress_proxy.bypass", sorted({*p.get("bypass", []), *hit}))])]


def private_endpoints(d: Doc) -> list[dict]:
    n = d.account["network"]
    if n.get("nat", True):
        return []
    have = set(n.get("vpc_endpoints", []))
    miss = [e for e in REQUIRED_ENDPOINTS if e not in have]
    if not miss:
        return []
    return [_f("PRIVATE_ENDPOINTS", "No NAT and missing private endpoints", f"the VPC has no NAT gateway, so nodes reach AWS only through endpoints; missing {', '.join(miss)} ({len(miss)} of {len(REQUIRED_ENDPOINTS)})",
               "install config", "Create the missing VPC endpoints in the install plan", [("account.network.vpc_endpoints", sorted(have | set(miss)))])]


def k8s_version(d: Doc) -> list[dict]:
    rel = str(d.install["release"])
    if rel not in RELEASES:
        return []
    lo, hi = RELEASES[rel]
    v = str(d.install["k8s_version"])
    if minor(lo) <= minor(v) <= minor(hi):
        return []
    if minor(v) < minor(lo):
        return [_f("K8S_VERSION", "Kubernetes version outside the release window", f"release {rel} supports Kubernetes {lo} to {hi}; the cluster runs {v}, older than the window",
                   "customer action", f"Upgrade the cluster to {lo} before the install", [("install.k8s_version", lo)])]
    fits = [r for r, (a, b) in RELEASES.items() if minor(a) <= minor(v) <= minor(b) and 0 <= minor(CONTROL_PLANE) - minor(r) <= SKEW_MINORS]
    return [_f("K8S_VERSION", "Kubernetes version outside the release window", f"release {rel} supports Kubernetes {lo} to {hi}; the cluster runs {v}, newer than the window",
               "install config", f"Install release {fits[0]}, whose window includes {v}" if fits else f"No release inside the skew limit supports {v} yet; hold the cluster at {hi}",
               [("install.release", fits[0])] if fits else [])]


def release_skew(d: Doc) -> list[dict]:
    rel = str(d.install["release"])
    gap = minor(CONTROL_PLANE) - minor(rel)
    if 0 <= gap <= SKEW_MINORS:
        return []
    why = "newer than the control plane" if gap < 0 else f"{gap} minor releases behind it"
    target = CONTROL_PLANE if gap < 0 else f"{int(CONTROL_PLANE.split('.')[0])}.{int(CONTROL_PLANE.split('.')[1]) - SKEW_MINORS}"
    return [_f("RELEASE_SKEW", "Release outside the skew limit", f"deployment release {rel} is {why} ({CONTROL_PLANE}); the limit is {SKEW_MINORS} minor release behind", "install config", f"Install release {target}", [("install.release", target)])]


def boundary(d: Doc) -> list[dict]:
    req = d.account["trust"].get("boundary_required")
    if req and not d.install.get("permission_boundary"):
        return [_f("BOUNDARY", "Installer roles would be created without the permission boundary", f"the customer requires boundary {req}; the install config sets none, so role creation is denied or the roles exceed policy",
                   "install config", f"Attach {req} to every role the install creates", [("install.permission_boundary", req)])]
    return []


def standing_access(d: Doc) -> list[dict]:
    if d.account["trust"].get("vendor_standing_access"):
        return [_f("STANDING_ACCESS", "A standing vendor role exists in the account", "the account trusts the vendor's principal permanently; the product promise is no standing access",
                   "customer action", "Replace it with a break-glass role: assumed only with a named approver, one hour, audited", [("account.trust.vendor_standing_access", False)])]
    return []


RUN = [("REGION", region), ("SCP_ACTION", scp_action), ("EGRESS", egress), ("TLS_INSPECTION", tls_inspection), ("PRIVATE_ENDPOINTS", private_endpoints),
       ("K8S_VERSION", k8s_version), ("RELEASE_SKEW", release_skew), ("BOUNDARY", boundary), ("STANDING_ACCESS", standing_access)]
