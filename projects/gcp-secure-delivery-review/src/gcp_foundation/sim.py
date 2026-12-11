"""Deterministic model of the estate: permissions, exposure, recovery, drift, pipeline gates."""

from __future__ import annotations

from typing import Any

from . import data

Env = dict[str, Any]
KINDS = ("iam", "net", "sql", "tf", "ci")


def granted(sa: dict[str, Any]) -> set[str]:
    return set().union(*(data.ROLE_PERMS[r] for r in sa["roles"]))


def unused(sa: dict[str, Any]) -> int:
    return len(granted(sa) - set(sa["used"]))


def primitive(sa: dict[str, Any]) -> bool:
    return any(r in data.PRIMITIVE for r in sa["roles"])


def min_cover(used: list[str]) -> tuple[list[str], list[str]]:
    """Greedy smallest set of predefined roles covering the used permissions."""
    left, roles = set(used), []
    pool = {r: p for r, p in data.ROLE_PERMS.items() if r not in data.PRIMITIVE}
    while left:
        best = max(pool, key=lambda r: (len(pool[r] & left), -len(pool[r]), r), default=None)
        if best is None or not pool[best] & left:
            break
        roles.append(best)
        left -= pool[best]
    return sorted(roles), sorted(left)


def narrow_order(env: Env) -> list[dict[str, Any]]:
    return sorted((s for s in env["service_accounts"] if primitive(s)), key=lambda s: (-unused(s), s["id"]))


def is_open(rule: dict[str, Any]) -> bool:
    return data.OPEN in rule["src"] and bool(set(rule["ports"]) & data.SENSITIVE_PORTS)


def open_rules(env: Env) -> list[dict[str, Any]]:
    return [r for r in env["firewall"] if is_open(r)]


def backup_usd(inst: dict[str, Any], days: int | None = None, pitr: bool | None = None) -> float:
    d = inst["backup_days"] if days is None else days
    p = inst["pitr"] if pitr is None else pitr
    base = inst["storage_gb"] * data.BACKUP_USD_GB_MONTH
    return round(base * (1 + data.INCREMENTAL_PCT_DAY * (d - 1)) + (base * data.PITR_LOG_PCT if p else 0), 2)


def sql_gaps(env: Env, inst: dict[str, Any]) -> list[str]:
    if not inst["phi"]:
        return []
    pol = env["policy"]
    gaps = []
    if inst["backup_days"] < pol["min_backup_days"]:
        gaps.append("backup_retention")
    if not inst["pitr"]:
        gaps.append("pitr")
    if not inst["deletion_protection"]:
        gaps.append("deletion_protection")
    if inst["restore_test_days"] > pol["max_restore_age_days"]:
        gaps.append("restore_test")
    return gaps


def drift_order(state: dict[str, Any]) -> list[dict[str, Any]]:
    return sorted(state["drifted"], key=lambda d: (d["action"] == "replace", d["addr"]))


def pipeline_gaps(env: Env) -> list[str]:
    p, gaps = env["pipeline"], []
    if p["auth"] == "sa_key" and p["key_age_days"] > env["policy"]["max_key_age_days"]:
        gaps.append("long_lived_key")
    if not p["plan_approval"]:
        gaps.append("plan_approval")
    if not p["policy_check"]:
        gaps.append("policy_check")
    return gaps


def metrics(env: Env) -> dict[str, Any]:
    return {
        "primitive_sas": sum(primitive(s) for s in env["service_accounts"]),
        "unused_perms": sum(unused(s) for s in env["service_accounts"]),
        "open_ingress": len(open_rules(env)),
        "sql_gaps": sum(len(sql_gaps(env, i)) for i in env["sql"]),
        "drifted": sum(len(s["drifted"]) for s in env["tf_states"]),
        "pipeline_gaps": len(pipeline_gaps(env)),
    }


CONTROLS = [
    ("CC6.1", "Logical access: least privilege", "primitive_sas", "service accounts with a primitive role"),
    ("CC6.6", "Boundary protection", "open_ingress", "firewall rules open to the internet on sensitive ports"),
    ("A1.2", "Backup and recovery of regulated data", "sql_gaps", "backup, PITR, deletion-protection or restore-test gaps on customer-data databases"),
    ("CC8.1", "Change management", "change_gaps", "unreviewed pipeline gates plus resources drifted from Terraform"),
]


def evidence(env: Env) -> list[dict[str, Any]]:
    m = metrics(env)
    m["change_gaps"] = m["pipeline_gaps"] + m["drifted"]
    return [{"control": c, "title": t, "count": m[k], "what": w, "status": "pass" if m[k] == 0 else "fail",
             "source": "computed from the configuration snapshot"} for c, t, k, w in CONTROLS]


def summary(env: Env) -> dict[str, Any]:
    areas = []
    for s in env["service_accounts"]:
        areas.append({"area": "IAM", "item": s["id"], "detail": ", ".join(s["roles"]) +
                      f" ({len(granted(s))} permissions granted, {len(s['used'])} used)",
                      "ok": not primitive(s)})
    for r in env["firewall"]:
        areas.append({"area": "Network", "item": r["id"],
                      "detail": f"{', '.join(r['src'])} to port {', '.join(map(str, r['ports']))}",
                      "ok": not is_open(r)})
    for i in env["sql"]:
        g = sql_gaps(env, i)
        areas.append({"area": "Cloud SQL", "item": i["id"],
                      "detail": f"{'customer PII' if i['phi'] else 'no customer PII'}, {i['backup_days']} day backups, "
                                f"PITR {'on' if i['pitr'] else 'off'}, restore tested {i['restore_test_days']} days ago",
                      "ok": not g})
    for s in env["tf_states"]:
        areas.append({"area": "Terraform", "item": s["id"],
                      "detail": f"{s['resources']} resources, {len(s['drifted'])} drifted", "ok": not s["drifted"]})
    p = env["pipeline"]
    auth = "workload identity" if p["auth"] == "wif" else f"service account key, {p['key_age_days']} days old"
    areas.append({"area": "Pipeline", "item": p["id"],
                  "detail": f"{auth}, plan approval {'on' if p['plan_approval'] else 'off'}, "
                            f"policy check {'on' if p['policy_check'] else 'off'}",
                  "ok": not pipeline_gaps(env)})
    return {"name": env["name"], "metrics": metrics(env), "areas": areas}


def parse(change: str) -> tuple[str, list[str]]:
    kind, *a = change.split(":")
    ok = {"iam": ("narrow",), "net": ("close", "restrict"), "sql": ("protect",),
          "tf": ("reconcile",), "ci": ("harden",)}
    if kind not in ok or not a or a[0] not in ok[kind]:
        raise ValueError(change)
    return kind, a


def apply_change(env: Env, change: str) -> Env:
    env = data.clone(env)
    kind, a = parse(change)
    if kind == "iam":
        ids = {s["id"] for s in narrow_order(env)[: int(a[1])]}
        for s in env["service_accounts"]:
            if s["id"] in ids:
                s["roles"] = min_cover(s["used"])[0]
    elif kind == "net":
        r = next(x for x in env["firewall"] if x["id"] == a[1])
        if a[0] == "close":
            env["firewall"].remove(r)
        else:
            r["src"] = sorted(r["legit_7d"]) or [data.IAP_RANGE]
            r["scan_7d"] = 0
    elif kind == "sql":
        i = next(x for x in env["sql"] if x["id"] == a[1])
        i.update(backup_days=max(i["backup_days"], env["policy"]["min_backup_days"]), pitr=True,
                 deletion_protection=True, restore_test_days=0)
    elif kind == "tf":
        st = next(x for x in env["tf_states"] if x["id"] == a[1])
        gone = {d["addr"] for d in drift_order(st)[: int(a[2])]}
        st["drifted"] = [d for d in st["drifted"] if d["addr"] not in gone]
    else:
        p = env["pipeline"]
        p.update(auth="wif", key_age_days=0, plan_approval=True, policy_check=True)
    return env
