"""Deterministic model: drift, provisioning, idle cost, cluster support, release hygiene."""

from __future__ import annotations

from typing import Any

from . import data

Env = dict[str, Any]


def vkey(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.lstrip("v").split("."))


def tpl(env: Env, id_: str) -> dict[str, Any]:
    return next(t for t in env["templates"] if t["id"] == id_)


def drifted(env: Env, template: str | None = None) -> list[dict[str, Any]]:
    git = {t["id"]: t["git_version"] for t in env["templates"]}
    out = [w for w in env["workspaces"] if w["version"] != git[w["template"]]
           and (template is None or w["template"] == template)]
    return sorted(out, key=lambda w: (w["active"], w["id"]))


def waste_hours(w: dict[str, Any], autostop: int | None) -> float:
    return w["idle_h_day"] if autostop is None else min(w["idle_h_day"], autostop)


def idle_usd_month(env: Env, template: str | None = None, autostop: int | None = -1) -> float:
    total = 0.0
    for w in env["workspaces"]:
        if template and w["template"] != template:
            continue
        stop = tpl(env, w["template"])["autostop_h"] if autostop == -1 else autostop
        total += waste_hours(w, stop) * w["usd_hour"] * 30
    return round(total, 2)


def fail_rate(t: dict[str, Any]) -> float:
    return round(sum(t["failures"].values()) / t["attempts"], 4) if t["attempts"] else 0.0


def dominant_cause(t: dict[str, Any]) -> str | None:
    return max(t["failures"], key=lambda k: t["failures"][k]) if t["failures"] else None


def stale_keys(env: Env) -> int:
    lim = env["policy"]["max_key_age_days"]
    return sum(1 for k in env["release"]["static_keys"] if k["age_days"] > lim)


def metrics(env: Env) -> dict[str, Any]:
    rel = env["release"]
    return {
        "drifted": len(drifted(env)),
        "failed_week": sum(sum(t["failures"].values()) for t in env["templates"]),
        "idle_usd_month": idle_usd_month(env),
        "support_days": env["cluster"]["support_days"],
        "static_keys": len(rel["static_keys"]),
        "unsigned": rel["artifacts_30d"] - rel["signed_30d"],
    }


def summary(env: Env) -> dict[str, Any]:
    git = {t["id"]: t["git_version"] for t in env["templates"]}
    rows = []
    for t in env["templates"]:
        ws = [w for w in env["workspaces"] if w["template"] == t["id"]]
        rows.append({"id": t["id"], "git_version": t["git_version"], "workspaces": len(ws),
                     "drifted": sum(1 for w in ws if w["version"] != git[t["id"]]),
                     "autostop_h": t["autostop_h"], "attempts": t["attempts"],
                     "fail_pct": round(100 * fail_rate(t), 1), "cause": dominant_cause(t),
                     "idle_usd_month": idle_usd_month(env, t["id"])})
    c = env["cluster"]
    return {"name": env["name"], "metrics": metrics(env), "templates": rows,
            "cluster": {"version": c["version"], "support_days": c["support_days"],
                        "nodes": sum(g["nodes"] for g in c["nodegroups"]), "addons": c["addons"]},
            "release": {**env["release"], "stale": stale_keys(env)}}


def parse(change: str) -> tuple[str, list[str]]:
    kind, *a = change.split(":")
    if kind not in ("reconcile", "autostop", "mirror", "upgrade", "addon", "release"):
        raise ValueError(change)
    return kind, a


def apply_change(env: Env, change: str) -> Env:
    env = data.clone(env)
    kind, a = parse(change)
    if kind == "reconcile":
        git = tpl(env, a[0])["git_version"]
        ids = {w["id"] for w in drifted(env, a[0])[: int(a[1])]}
        for w in env["workspaces"]:
            if w["id"] in ids:
                w["version"] = git
    elif kind == "autostop":
        tpl(env, a[0])["autostop_h"] = int(a[1])
    elif kind == "mirror":
        tpl(env, a[0])["failures"].pop("image_pull_rate_limit", None)
    elif kind == "addon":
        if a[0] not in env["cluster"]["addons"]:
            raise KeyError(a[0])
        env["cluster"]["addons"][a[0]] = a[1]
    elif kind == "upgrade":
        env["cluster"]["version"] = a[0]
        env["cluster"]["support_days"] = data.SUPPORT_DAYS[a[0]]
    else:
        r = env["release"]
        r["static_keys"] = []
        r["signed_30d"] = r["artifacts_30d"]
    return env
