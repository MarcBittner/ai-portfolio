from __future__ import annotations

import copy
import hashlib

from .catalog import ENVIRONMENTS, SCALED, SPEC

SECURITY = {"allow_unauthenticated", "public_access_prevention", "point_in_time_recovery", "uniform_bucket_level_access"}

DRIFT = {
    "console-hotfix": "Someone widened scaling in the console during an incident and never put it back.",
    "security-slip": "A bucket and a database were loosened by hand.",
    "none": "Live matches the code.",
}


def desired(env: str = "prod") -> list[dict]:
    cfg = ENVIRONMENTS[env]
    out = []
    for r in copy.deepcopy(SPEC):
        r["name"] = cfg["prefix"] + r["name"]
        for k in SCALED & set(r["attrs"]):
            r["attrs"][k] = max(1, int(r["attrs"][k] * cfg["scale"]))
        out.append(r)
    return out


def _lit(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v) if isinstance(v, int) else f'"{v}"'


def render_hcl(env: str = "prod") -> str:
    blocks = []
    for r in desired(env):
        body = "\n".join(f"  {k} = {_lit(v)}" for k, v in sorted(r["attrs"].items()))
        blocks.append(f'resource "{r["type"]}" "{r["name"]}" {{\n{body}\n}}')
    return "\n\n".join(blocks) + "\n"


def fingerprint(env: str = "prod") -> str:
    return hashlib.sha256(render_hcl(env).encode()).hexdigest()[:12]


def live_state(scenario: str) -> list[dict]:
    live = copy.deepcopy(desired("prod"))
    by = {r["name"]: r for r in live}
    if scenario == "console-hotfix":
        by["ingest-api"]["attrs"].update(max_instances=100, min_instances=0)
        by["agent-api"]["attrs"]["memory"] = "2Gi"
    elif scenario == "security-slip":
        by["raw-landing"]["attrs"]["public_access_prevention"] = "inherited"
        by["records"]["attrs"]["point_in_time_recovery"] = "DISABLED"
        del by["analytics"]["attrs"]["default_table_expiration_days"]
        live.append({"type": "google_storage_bucket", "name": "tmp-export-q3", "attrs": {"uniform_bucket_level_access": False}})
    elif scenario != "none":
        raise KeyError(scenario)
    return live


def drift(live: list[dict], env: str = "prod") -> list[dict]:
    want = {r["name"]: r for r in desired(env)}
    have = {r["name"]: r for r in live}
    out = []
    for name, r in want.items():
        if name not in have:
            out.append({"resource": f'{r["type"]}.{name}', "attr": None, "want": None, "have": None, "action": "create", "risk": "medium"})
            continue
        for k, v in r["attrs"].items():
            got = have[name]["attrs"].get(k)
            if got != v:
                out.append({"resource": f'{r["type"]}.{name}', "attr": k, "want": v, "have": got, "action": "update in place", "risk": "high" if k in SECURITY else "low"})
    for name, r in have.items():
        if name not in want:
            out.append({"resource": f'{r["type"]}.{name}', "attr": None, "want": None, "have": "exists", "action": "unmanaged: a person decides to import or remove", "risk": "high"})
    return out


def apply(live: list[dict], env: str = "prod") -> list[dict]:
    want = {r["name"]: r for r in desired(env)}
    out = [copy.deepcopy(r) for r in live if r["name"] not in want]
    for name, r in want.items():
        out.append(copy.deepcopy(r))
    return out


def report(scenario: str) -> dict:
    live = live_state(scenario)
    d = drift(live)
    after = drift(apply(live))
    return {"scenario": scenario, "note": DRIFT[scenario], "drift": d, "after_apply": after, "fingerprint": fingerprint("prod"),
            "counts": {"high": sum(x["risk"] == "high" for x in d), "total": len(d)}}
