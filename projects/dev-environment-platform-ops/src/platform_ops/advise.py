"""Findings, change proposals and the blast-radius guard. Pure functions over an env."""

from __future__ import annotations

import math
from typing import Any

from . import data, sim

Env = dict[str, Any]
FAIL_MIN = 0.10
SAVINGS_MIN_USD = 100.0
FIXABLE = "image_pull_rate_limit"


def _check(rule: str, ok: bool, detail: str) -> dict[str, Any]:
    return {"rule": rule, "ok": ok, "detail": detail}


def next_minor(v: str) -> str:
    a, b = v.split(".")
    return f"{a}.{int(b) + 1}"


def missing_addons(env: Env, target: str) -> list[tuple[str, str, str]]:
    need = data.REQUIRES.get(target, {})
    have = env["cluster"]["addons"]
    return [(k, have.get(k, "0"), v) for k, v in need.items() if sim.vkey(have.get(k, "0")) < sim.vkey(v)]


def blast(env: Env, change: str) -> dict[str, Any]:
    kind, a = sim.parse(change)
    pol = env["policy"]
    checks: list[dict[str, Any]] = []
    scope = ""
    if kind == "reconcile":
        pick = sim.drifted(env, a[0])[: int(a[1])]
        act = sum(w["active"] for w in pick)
        scope = f"{len(pick)} workspaces rebuilt, {act} with a live session"
        checks.append(_check("change size", len(pick) <= pol["max_rebuild"],
                             f"{len(pick)} workspaces rebuilt, limit {pol['max_rebuild']} per change"))
        checks.append(_check("live sessions", act <= pol["max_active"],
                             f"{act} workspaces with a live session, limit {pol['max_active']}"))
        checks.append(_check("data", True, "home volumes are kept; unsaved terminal state is lost"))
    elif kind == "autostop":
        h = int(a[1])
        n = sum(1 for w in env["workspaces"] if w["template"] == a[0] and w["idle_h_day"] > h)
        scope = f"{n} workspaces stop after {h} idle hours"
        checks.append(_check("autostop floor", h >= pol["min_autostop_h"],
                             f"{h} h idle before stop, minimum {pol['min_autostop_h']} h"))
        checks.append(_check("live sessions", True, "only workspaces with no connection are stopped"))
    elif kind == "mirror":
        scope = f"new {a[0]} provisions only"
        checks.append(_check("monthly cost", pol["mirror_budget_usd"] >= data.MIRROR_USD_MONTH,
                             f"+${data.MIRROR_USD_MONTH:.0f}/month, budget ${pol['mirror_budget_usd']:g}"))
        checks.append(_check("running workspaces", True, "no running workspace is touched"))
    elif kind == "upgrade":
        cur = env["cluster"]["version"]
        miss = missing_addons(env, a[0])
        groups = env["cluster"]["nodegroups"]
        total = sum(g["nodes"] for g in groups)
        pct = round(100 * max(g["nodes"] for g in groups) / total)
        scope = f"control plane {cur} to {a[0]}, then {len(groups)} node groups rolled"
        checks.append(_check("version skew", a[0] == next_minor(cur), f"{cur} to {a[0]}: one minor at a time"))
        checks.append(_check("add-on compatibility", not miss,
                             "all add-ons support " + a[0] if not miss else
                             "; ".join(f"{n} {h} needs {r}" for n, h, r in miss)))
        checks.append(_check("largest node group", pct <= pol["max_group_pct"],
                             f"{pct}% of nodes roll together, limit {pol['max_group_pct']}%"))
    elif kind == "addon":
        scope = f"{a[0]} rolling restart"
        checks.append(_check("rollout", True, f"{a[0]} {env['cluster']['addons'][a[0]]} to {a[1]}, rolling, no downtime"))
    else:
        r = env["release"]
        scope = f"{len(r['targets'])} publish targets: " + ", ".join(r["targets"])
        checks.append(_check("release in flight", not r["in_flight"],
                             "no release running" if not r["in_flight"] else "a release is running"))
        checks.append(_check("dry run", r["dry_run_ok"], "OIDC publish dry run on a test tag passed"
                             if r["dry_run_ok"] else "dry run failed"))
    return {"scope": scope, "checks": checks, "blocked": any(not c["ok"] for c in checks)}


def _diff(env: Env, change: str) -> list[str]:
    kind, a = sim.parse(change)
    if kind == "reconcile":
        t = sim.tpl(env, a[0])
        pick = sim.drifted(env, a[0])[: int(a[1])]
        return [f"template {a[0]} ({len(pick)} workspaces)", f"- version: {pick[0]['version']}",
                f"+ version: {t['git_version']}   # rebuild from git"]
    if kind == "autostop":
        cur = sim.tpl(env, a[0])["autostop_h"]
        return [f"template {a[0]}", f"- autostop: {'none' if cur is None else f'{cur}h'}", f"+ autostop: {a[1]}h"]
    if kind == "mirror":
        return [f"template {a[0]}", "- image registry: public hub (anonymous pulls)",
                "+ image registry: private pull-through cache"]
    if kind == "upgrade":
        return ["cluster", f"- version: {env['cluster']['version']}", f"+ version: {a[0]}"]
    if kind == "addon":
        return [f"add-on {a[0]}", f"- version: {env['cluster']['addons'][a[0]]}", f"+ version: {a[1]}"]
    return ["workflow release.yml", "- aws keys: static secrets (PUBLISH_KEY_ID, BUCKET_KEY_ID)",
            "+ aws auth: OIDC role, 15 minute credentials", "- artifacts: unsigned", "+ artifacts: keyless signature"]


def _rationale(env: Env, kind: str, a: list[str], x: dict[str, Any]) -> str:
    if kind == "reconcile":
        return (f"{x['n']} of {x['total']} {a[0]} workspaces run {x['old']} while git is at {x['new']}: the "
                f"live infrastructure no longer matches the reviewed template. Rebuilding {a[1]} workspaces "
                f"restores them to {x['new']}; {x['active']} have a live session.")
    if kind == "autostop":
        return (f"{x['n']} {a[0]} workspaces sit idle {x['idle']:g} hours a day with no autostop, "
                f"${x['now']:,.0f}/month of compute. Stopping after {a[1]} idle hours cuts it to ${x['after']:,.0f}.")
    if kind == "mirror":
        return (f"{a[0]} provisioning fails {x['pct']:.1f}% of the time ({x['failed']} of {x['attempts']} "
                f"this week); {x['cause_n']} failures are image pull rate limits from the public registry. "
                f"A private pull-through cache removes them for ${data.MIRROR_USD_MONTH:.0f}/month.")
    if kind == "upgrade":
        return (f"Cluster version {x['cur']} leaves standard support in {x['days']} days; after that extended "
                f"support adds ${data.EXT_SUPPORT_USD_MONTH:,.0f}/month. Move to {a[0]} one minor version at a time.")
    return (f"{x['stale']} of {x['keys']} static cloud keys are older than {x['lim']} days (oldest {x['oldest']} "
            f"days) and {x['unsigned']} of {x['artifacts']} artifacts published in 30 days are unsigned. Replace "
            f"the keys with short-lived OIDC credentials and sign every artifact.")


def findings(env: Env) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    base = sim.metrics(env)
    pol = env["policy"]

    def add(kind: str, target: str, title: str, change: str, extra: dict[str, Any], sev: int,
            alt: str | None = None) -> None:
        ck, a = sim.parse(change)
        bl = blast(env, change)
        rec = {"id": change, "kind": kind, "target": target, "title": title, "severity": sev,
               "diff": _diff(env, change), "before": base, "after": sim.metrics(sim.apply_change(env, change)),
               "blast": bl, "rationale": _rationale(env, ck, a, extra), "facts": extra}
        if alt and bl["blocked"]:
            ak, aa = sim.parse(alt)
            rec["alternative"] = {"id": alt, "label": _alt_label(env, ak, aa), "blast": blast(env, alt),
                                  "diff": _diff(env, alt), "before": base,
                                  "after": sim.metrics(sim.apply_change(env, alt)),
                                  "rationale": _alt_why(ak, aa)}
        out.append(rec)

    c = env["cluster"]
    if c["support_days"] < 60:
        tgt = next_minor(c["version"])
        miss = missing_addons(env, tgt)
        alt = f"addon:{miss[0][0]}:{miss[0][2]}" if miss else None
        add("k8s_upgrade", "cluster", f"Upgrade the cluster to {tgt}", f"upgrade:{tgt}",
            {"cur": c["version"], "days": c["support_days"]}, 1, alt)

    r = env["release"]
    if sim.stale_keys(env) or r["signed_30d"] < r["artifacts_30d"]:
        ex = {"stale": sim.stale_keys(env), "keys": len(r["static_keys"]), "lim": pol["max_key_age_days"],
              "oldest": max((k["age_days"] for k in r["static_keys"]), default=0),
              "unsigned": r["artifacts_30d"] - r["signed_30d"], "artifacts": r["artifacts_30d"]}
        add("release_hardening", "release.yml", "Short-lived credentials and signing for the release workflow",
            "release:harden", ex, 2)

    for t in env["templates"]:
        rate = sim.fail_rate(t)
        if rate >= FAIL_MIN and sim.dominant_cause(t) == FIXABLE:
            ex = {"pct": 100 * rate, "failed": sum(t["failures"].values()), "attempts": t["attempts"],
                  "cause_n": t["failures"][FIXABLE]}
            add("provision_failures", t["id"], f"Stop image pull failures in {t['id']}", f"mirror:{t['id']}", ex, 3)

    for t in env["templates"]:
        d = sim.drifted(env, t["id"])
        if d:
            n = len(d)
            ex = {"n": n, "total": sum(1 for w in env["workspaces"] if w["template"] == t["id"]),
                  "old": d[0]["version"], "new": t["git_version"], "active": sum(w["active"] for w in d)}
            alt = None
            if n > pol["max_rebuild"]:
                waves = math.ceil(n / pol["max_rebuild"])
                alt = f"reconcile:{t['id']}:{math.ceil(n / waves)}"
            add("template_drift", t["id"], f"Reconcile {t['id']} workspaces to git", f"reconcile:{t['id']}:{n}",
                ex, 4, alt)

    for t in env["templates"]:
        rec_h = pol["rec_autostop_h"]
        cur = t["autostop_h"]
        if cur is not None and cur <= rec_h:
            continue
        now = sim.idle_usd_month(env, t["id"])
        after = sim.idle_usd_month(env, t["id"], rec_h)
        if now - after >= SAVINGS_MIN_USD:
            n = sum(1 for w in env["workspaces"] if w["template"] == t["id"])
            idle = max(w["idle_h_day"] for w in env["workspaces"] if w["template"] == t["id"])
            add("idle_workspaces", t["id"], f"Autostop idle {t['id']} workspaces", f"autostop:{t['id']}:{rec_h}",
                {"n": n, "idle": idle, "now": now, "after": after}, 5)
    out.sort(key=lambda f: f["severity"])
    return out


def _alt_label(env: Env, kind: str, a: list[str]) -> str:
    if kind == "addon":
        return f"Upgrade add-on {a[0]} to {a[1]} first"
    return f"Rebuild {a[1]} workspaces now"


def _alt_why(kind: str, a: list[str]) -> str:
    if kind == "addon":
        return f"The cluster upgrade is blocked until {a[0]} supports the new version; this is the prerequisite."
    return "First wave; the rest is proposed again afterwards."


def converge(env: Env, limit: int = 14) -> tuple[Env, list[str]]:
    applied: list[str] = []
    for _ in range(limit):
        step = None
        for f in findings(env):
            cand = f["id"] if not f["blast"]["blocked"] else (f.get("alternative") or {}).get("id")
            if cand and not blast(env, cand)["blocked"]:
                step = cand
                break
        if step is None:
            break
        env = sim.apply_change(env, step)
        applied.append(step)
    return env, applied
