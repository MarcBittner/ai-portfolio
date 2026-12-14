"""Findings, change proposals and the blast-radius guard. Pure functions over an env."""

from __future__ import annotations

from typing import Any

from . import data, sim

Env = dict[str, Any]


def _check(rule: str, ok: bool, detail: str) -> dict[str, Any]:
    return {"rule": rule, "ok": ok, "detail": detail}


def _n(v: int) -> str:
    return f"{v:,}"


def blast(env: Env, change: str) -> dict[str, Any]:
    kind, a = sim.parse(change)
    pol = env["policy"]
    checks: list[dict[str, Any]] = []
    if kind == "iam":
        n = int(a[1])
        pick = sim.narrow_order(env)[:n]
        scope = f"{len(pick)} service accounts change roles: {', '.join(s['id'] for s in pick)}"
        checks.append(_check("change size", len(pick) <= pol["max_principals"],
                             f"{len(pick)} principals in one change, limit {pol['max_principals']}"))
        bad = [f"{s['id']}: {u}" for s in pick for u in sim.min_cover(s["used"])[1]]
        checks.append(_check("observed usage covered", not bad,
                             "every permission used in the last 90 days is covered by the new roles"
                             if not bad else "no predefined role covers " + "; ".join(bad)))
        projects = sorted({s["project"] for s in pick})
        checks.append(_check("projects touched", len(projects) <= 2, f"{len(projects)} projects: {', '.join(projects)}"))
    elif kind == "net":
        r = next(x for x in env["firewall"] if x["id"] == a[1])
        legit = sum(r["legit_7d"].values())
        scope = f"rule {r['id']} on {r['network']}, {r['service_projects']} service projects"
        if a[0] == "close":
            checks.append(_check("live traffic", legit == 0,
                                 f"{_n(legit)} legitimate connections in 7 days would be dropped"
                                 + (f" (from {', '.join(sorted(r['legit_7d']))})" if legit else "")
                                 if legit else "no legitimate connections in the last 7 days"))
        else:
            checks.append(_check("observed sources covered", True,
                                 f"{_n(legit)} legitimate connections from {', '.join(sorted(r['legit_7d']))} stay allowed"))
        checks.append(_check("service projects", r["service_projects"] <= pol["max_service_projects"],
                             f"{r['service_projects']} service projects use this network, limit {pol['max_service_projects']}"))
    elif kind == "sql":
        i = next(x for x in env["sql"] if x["id"] == a[1])
        delta = round(sim.backup_usd(i, max(i["backup_days"], pol["min_backup_days"]), True) - sim.backup_usd(i), 2)
        scope = f"instance {i['id']}, {i['storage_gb']} GB"
        checks.append(_check("monthly cost", delta <= pol["sql_budget_usd"],
                             f"+${delta:,.2f}/month of backup storage, limit ${pol['sql_budget_usd']:,.0f}"))
        checks.append(_check("terraform plan", True, "0 to destroy: settings change in place, no instance replacement"))
    elif kind == "tf":
        st = next(x for x in env["tf_states"] if x["id"] == a[1])
        pick = sim.drift_order(st)[: int(a[2])]
        rep = sum(d["action"] == "replace" for d in pick)
        scope = f"{len(pick)} of {st['resources']} resources in state {st['id']}"
        checks.append(_check("change size", len(pick) <= pol["max_apply"],
                             f"{len(pick)} resources in one apply, limit {pol['max_apply']}"))
        checks.append(_check("replacements", rep <= pol["max_replace"],
                             f"{rep} resources destroyed and recreated, limit {pol['max_replace']} per apply"))
        checks.append(_check("state lock", not st["locked"], "state is free" if not st["locked"] else "state is locked"))
    else:
        p = env["pipeline"]
        scope = f"pipeline {p['id']}, {p['runs_week']} runs a week"
        checks.append(_check("run in flight", not p["in_flight"], "no deploy running" if not p["in_flight"] else "a deploy is running"))
        checks.append(_check("dry run", p["dry_run_ok"], "plan-only run with workload identity passed" if p["dry_run_ok"] else "dry run failed"))
    return {"scope": scope, "checks": checks, "blocked": any(not c["ok"] for c in checks)}


def _diff(env: Env, change: str) -> list[str]:
    kind, a = sim.parse(change)
    if kind == "iam":
        out: list[str] = []
        for s in sim.narrow_order(env)[: int(a[1])]:
            out += [f"google_project_iam_member.{s['id']}  ({s['project']})", "- role = \"roles/editor\""]
            out += [f"+ role = \"{r}\"" for r in sim.min_cover(s["used"])[0]]
        return out
    if kind == "net":
        r = next(x for x in env["firewall"] if x["id"] == a[1])
        out = [f"google_compute_firewall.{r['id']}"]
        if a[0] == "close":
            return [*out, f"- source_ranges = {r['src']}".replace("'", '"'), "- (rule deleted)"]
        return [*out, f"- source_ranges = {r['src']}".replace("'", '"'),
                f"+ source_ranges = {sorted(r['legit_7d'])}".replace("'", '"')]
    if kind == "sql":
        i = next(x for x in env["sql"] if x["id"] == a[1])
        return [f"google_sql_database_instance.{i['id']}",
                f"- backup_retained_days = {i['backup_days']}", f"+ backup_retained_days = {max(i['backup_days'], env['policy']['min_backup_days'])}",
                "- point_in_time_recovery_enabled = false", "+ point_in_time_recovery_enabled = true",
                "- deletion_protection = false", "+ deletion_protection = true",
                "+ google_cloud_scheduler_job.restore_test  # monthly restore into a scratch instance"]
    if kind == "tf":
        st = next(x for x in env["tf_states"] if x["id"] == a[1])
        return [f"terraform apply  # state {st['id']}"] + [
            f"{'-/+' if d['action'] == 'replace' else ' ~ '} {d['addr']}" for d in sim.drift_order(st)[: int(a[2])]]
    p = env["pipeline"]
    return [f"workflow {p['id']}", "- credentials: service account key secret", "+ credentials: workload identity federation, 1 hour token",
            "+ job plan: required reviewer before apply", "+ job policy: conftest run on every plan, fail closed"]


def _label(kind: str, a: list[str]) -> str:
    if kind == "iam":
        return f"Replace roles/editor on {a[1]} service accounts"
    if kind == "net":
        return f"{'Delete' if a[0] == 'close' else 'Restrict'} firewall rule {a[1]}"
    if kind == "sql":
        return f"Protect {a[1]}: retention, PITR, deletion protection, restore test"
    if kind == "tf":
        return f"Reconcile {a[2]} drifted resources in {a[1]}"
    return f"Harden pipeline {a[1]}"


def findings(env: Env) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    base = sim.metrics(env)
    pol = env["policy"]

    def add(kind: str, target: str, sev: int, change: str, why: str, facts: dict[str, Any],
            alt: tuple[str, str] | None = None) -> None:
        ck, a = sim.parse(change)
        bl = blast(env, change)
        rec = {"id": change, "kind": kind, "target": target, "title": _label(ck, a), "severity": sev,
               "diff": _diff(env, change), "before": base, "after": sim.metrics(sim.apply_change(env, change)),
               "blast": bl, "rationale": why, "facts": facts}
        if alt and bl["blocked"]:
            ak, aa = sim.parse(alt[0])
            rec["alternative"] = {"id": alt[0], "label": _label(ak, aa), "blast": blast(env, alt[0]),
                                  "diff": _diff(env, alt[0]), "before": base,
                                  "after": sim.metrics(sim.apply_change(env, alt[0])), "rationale": alt[1]}
        out.append(rec)

    for r in sim.open_rules(env):
        legit = sum(r["legit_7d"].values())
        ports = ", ".join(map(str, sorted(set(r["ports"]) & data.SENSITIVE_PORTS)))
        why = (f"Firewall rule {r['id']} on {r['network']} lets 0.0.0.0/0 reach port {ports}. In the last 7 days "
               f"{_n(legit)} connections came from {', '.join(sorted(r['legit_7d'])) or 'no known partner'} and "
               f"{_n(r['scan_7d'])} from unknown internet addresses. Closing the rule is the clean fix; "
               f"narrowing the source to the observed range keeps the legitimate traffic.")
        alt = (f"net:restrict:{r['id']}", "Keeps the observed partner range and drops everything else.") if legit else None
        add("open_ingress", r["id"], 1, f"net:close:{r['id']}", why, {"legit": legit, "scan": r["scan_7d"]}, alt)

    prim = sim.narrow_order(env)
    if prim:
        gr = sum(len(sim.granted(s)) for s in prim)
        un = sum(sim.unused(s) for s in prim)
        n = len(prim)
        why = (f"{n} workload service accounts hold roles/editor: together {_n(gr)} permissions granted, "
               f"{_n(gr - un)} used in the last 90 days, {_n(un)} unused ({round(100 * un / gr)}%). "
               f"The smallest predefined roles that cover observed usage replace it.")
        alt = None
        if n > pol["max_principals"]:
            alt = (f"iam:narrow:{pol['max_principals']}", "First wave of the two accounts with the most unused permissions; the rest is proposed again afterwards.")
        add("iam_overgrant", "service-accounts", 2, f"iam:narrow:{n}", why, {"n": n, "granted": gr, "unused": un}, alt)

    for i in env["sql"]:
        gaps = sim.sql_gaps(env, i)
        if gaps:
            delta = round(sim.backup_usd(i, max(i["backup_days"], pol["min_backup_days"]), True) - sim.backup_usd(i), 2)
            names = {"backup_retention": f"{i['backup_days']} day backup retention (policy {pol['min_backup_days']})",
                     "pitr": "point-in-time recovery off", "deletion_protection": "deletion protection off",
                     "restore_test": f"last restore test {i['restore_test_days']} days ago (policy {pol['max_restore_age_days']})"}
            why = (f"{i['id']} holds customer PII and has {len(gaps)} recovery gaps: {'; '.join(names[g] for g in gaps)}. "
                   f"Fixing them adds about ${delta:,.2f}/month of backup storage.")
            add("sql_recovery", i["id"], 3, f"sql:protect:{i['id']}", why, {"gaps": gaps, "delta": delta})

    pg = sim.pipeline_gaps(env)
    if pg:
        p = env["pipeline"]
        key = f"a service account key {p['key_age_days']} days old" if "long_lived_key" in pg else "workload identity"
        miss = [m for m, g in (("reviewer on the plan", "plan_approval"), ("policy check", "policy_check")) if g in pg]
        why = (f"The {p['id']} pipeline ({p['runs_week']} runs a week) authenticates with {key}"
               + (f" and has no {' and no '.join(miss)} before apply" if miss else "")
               + f". {len(pg)} of 3 delivery controls are missing.")
        add("pipeline_gaps", p["id"], 4, f"ci:harden:{p['id']}", why, {"gaps": pg})

    for st in env["tf_states"]:
        d = sim.drift_order(st)
        if d:
            n, rep = len(d), sum(x["action"] == "replace" for x in d)
            why = (f"{n} resources in state {st['id']} were changed outside Terraform: {n - rep} in-place updates "
                   f"and {rep} that would be destroyed and recreated. One apply is limited to {pol['max_apply']} "
                   f"resources and {pol['max_replace']} replacement.")
            alt = None
            if n > pol["max_apply"] or rep > pol["max_replace"]:
                k = min(pol["max_apply"], n - rep + min(rep, pol["max_replace"]))
                alt = (f"tf:reconcile:{st['id']}:{k}", "Next wave: in-place updates first, at most one replacement; the rest is proposed again.")
            add("tf_drift", st["id"], 5, f"tf:reconcile:{st['id']}:{n}", why, {"n": n, "replace": rep}, alt)
    out.sort(key=lambda f: f["severity"])
    return out


def converge(env: Env, limit: int = 20) -> tuple[Env, list[str]]:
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
