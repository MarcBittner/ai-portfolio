"""Attack paths: internet -> open admin or web port -> instance -> role -> sensitive data."""

from .rules import ADMIN_PORTS, Finding

SENSITIVE = {"phi"}


def _index(inv):
    return {r["id"]: r for r in inv["resources"]}


def _role_reaches(role: dict, target: dict) -> bool:
    for s in role.get("allows", []):
        reach = "*" in s["resources"] or target["id"] in s["resources"]
        if reach and ("*" in s["actions"] or any(a.split(":")[0] in
                                                  ("s3", "rds") for a in s["actions"])):
            return True
    return False


def _entry(inst: dict, idx: dict) -> str | None:
    for sg_id in inst.get("security_groups", []):
        for rule in idx.get(sg_id, {}).get("ingress", []):
            if rule["cidr"] == "0.0.0.0/0":
                return f"internet -> {sg_id}:{rule['port']}"
    return None


def _foothold(inst: dict, entry: str) -> str | None:
    port = int(entry.rsplit(":", 1)[1])
    if inst.get("vulnerable_packages"):
        return "exploitable package " + inst["vulnerable_packages"][0]
    if port in ADMIN_PORTS:
        return f"admin port {port} open to the internet"
    return None


def find_paths(inv: dict) -> list[dict]:
    idx = _index(inv)
    paths = []
    for inst in (r for r in inv["resources"] if r["type"] == "ec2_instance"):
        entry = _entry(inst, idx)
        if not entry:
            continue
        foothold = _foothold(inst, entry)
        if not foothold:
            continue
        role = idx.get(inst.get("role", ""))
        if not role:
            continue
        for target in inv["resources"]:
            if target["type"] in ("s3_bucket", "rds_instance") \
                    and target.get("data") in SENSITIVE and _role_reaches(role, target):
                steps = [entry, f"{inst['id']} ({foothold})",
                         f"{role['id']} ({'imds token theft' if not inst.get('imdsv2_required') else 'assumed role'})",
                         f"{target['id']} ({target['data']})"]
                paths.append({"id": f"{inst['id']}>{target['id']}", "steps": steps,
                              "severity": "critical"})
    for r in inv["resources"]:
        if r["type"] in ("s3_bucket", "rds_instance") and r.get("data") in SENSITIVE \
                and (r.get("public") or r.get("publicly_accessible")):
            paths.append({"id": f"internet>{r['id']}",
                          "steps": ["internet", f"{r['id']} (phi, directly exposed)"],
                          "severity": "critical"})
    return paths


def rank_fixes(inv: dict, findings: list[Finding], paths: list[dict]) -> list[dict]:
    before = {p["id"] for p in paths}
    ranked = []
    for f in findings:
        after = {p["id"] for p in find_paths(apply_fix(inv, f.rule, f.resource))}
        broken = sorted(before - after)
        ranked.append({"rule": f.rule, "resource": f.resource, "title": f.title,
                       "severity": f.severity, "paths_broken": len(broken),
                       "path_ids": broken})
    ranked.sort(key=lambda x: (-x["paths_broken"], x["resource"], x["rule"]))
    return ranked


def apply_fix(inv: dict, rule: str, resource: str) -> dict:
    out = {"accounts": [dict(a) for a in inv["accounts"]],
           "resources": [dict(r) for r in inv["resources"]]}
    for r in out["resources"]:
        if r["id"] != resource:
            continue
        if rule == "S3_PUBLIC":
            r["public"] = False
        elif rule == "RDS_PUBLIC":
            r["publicly_accessible"] = False
        elif rule == "S3_UNENCRYPTED" or rule == "RDS_UNENCRYPTED":
            r["encrypted"] = True
        elif rule == "EC2_IMDSV1":
            r["imdsv2_required"] = True
        elif rule == "SG_OPEN_ADMIN":
            r["ingress"] = [i for i in r["ingress"]
                            if not (i["cidr"] == "0.0.0.0/0" and i["port"] in ADMIN_PORTS)]
        elif rule == "IAM_ADMIN":
            r["allows"] = [{"actions": ["s3:GetObject"], "resources": ["bucket-static"]}]
    for a in out["accounts"]:
        if a["id"] == resource:
            if rule == "TRAIL_PARTIAL":
                a["cloudtrail_all_regions"] = True
            elif rule == "ROOT_NO_MFA":
                a["root_mfa"] = True
    return out
