"""Reliability desk, developer-experience delivery path and DORA moves for a quarter plan."""

from __future__ import annotations

from devops_desk.domain import BY_ID, CHANGE_BY_ID, OPERATIONS


def _has(picks: list[str], *ids: str) -> bool:
    return any(x in picks for x in ids)


def _rotations(picks: list[str]) -> list[dict]:
    out = []
    trained = _has(picks, "oncall-alerting")
    for r in OPERATIONS["rotations"]:
        gap = r["engineers"] < r["min_cover"]
        after_engineers = r["engineers"] + 1 if (gap and trained) else r["engineers"]
        after_gap = after_engineers < r["min_cover"]
        out.append(
            {
                **r,
                "gap_today": gap,
                "after_engineers": after_engineers,
                "gap_after": after_gap,
                "note_today": f"{r['engineers']} engineers for {r['min_cover']} required in the rotation" if gap else "covered",
                "note_after": "cross-trained second engineer added by the on-call program" if (gap and trained) else "",
            }
        )
    return out


def _paging(picks: list[str]) -> dict:
    base = OPERATIONS["pages_per_week"]
    target = OPERATIONS["page_target"]
    if _has(picks, "alert-tuning"):
        factor = 0.3
        why = "the paging fixes remove the top causes"
    elif _has(picks, "oncall-alerting"):
        factor = 0.8
        why = "the on-call program routes and deduplicates pages; the top causes stay until the tuning item ships"
    else:
        factor = 1.0
        why = ""
    after = min(base, max(target, round(base * factor))) if factor < 1 else base
    causes = []
    for c in OPERATIONS["paging_causes"]:
        after_pages = round(c["pages"] * factor) if factor < 1 else c["pages"]
        causes.append({**c, "pages_after": after_pages})
    return {"today": base, "target": target, "after": after, "meets_target": after <= target, "why": why, "causes": causes}


def _dr(picks: list[str]) -> dict:
    d = OPERATIONS["dr"]
    today_reasons = []
    if d["restore_tested_days_ago"] > d["max_restore_age_days"]:
        today_reasons.append(f"restore last tested {d['restore_tested_days_ago']} days ago (every {d['max_restore_age_days']} days required)")
    if d["rpo_achieved_minutes"] > d["rpo_target_minutes"]:
        today_reasons.append(f"measured RPO {d['rpo_achieved_minutes']} minutes against a {d['rpo_target_minutes']}-minute target")
    if d["rto_achieved_minutes"] > d["rto_target_minutes"]:
        today_reasons.append(f"measured RTO {d['rto_achieved_minutes']} minutes against a {d['rto_target_minutes']}-minute target")
    if not d["failover_drilled"]:
        today_reasons.append("failover drill not yet run")
    planned = _has(picks, "restore-drills")
    after = {
        "restore_tested_days_ago": 0 if planned else d["restore_tested_days_ago"],
        "rpo_achieved_minutes": 10 if planned else d["rpo_achieved_minutes"],
        "rto_achieved_minutes": 45 if planned else d["rto_achieved_minutes"],
        "failover_drilled": planned or d["failover_drilled"],
    }
    after_reasons = [] if planned else list(today_reasons)
    return {
        "today": {**d, "ready": not today_reasons, "reasons": today_reasons},
        "after": {**d, **after, "ready": not after_reasons, "reasons": after_reasons},
        "closed_by": "restore-drills" if planned else "",
    }


def _incidents(picks: list[str]) -> list[dict]:
    out = []
    for inc in OPERATIONS["incidents"]:
        actions = []
        for a in inc["actions"]:
            closes = a["closes_with"] in picks
            gaps = []
            if not a["owner"]:
                gaps.append("no owner")
            if a["state"] == "overdue":
                gaps.append("overdue")
            if a["state"] == "done":
                after_state = "done"
            elif closes:
                after_state = "closes this quarter"
            else:
                after_state = "open"
            actions.append({**a, "gaps": gaps, "after_state": after_state})
        unowned = sum(1 for a in actions if not a["owner"] and a["state"] != "done")
        overdue = sum(1 for a in actions if a["state"] == "overdue")
        closed = sum(1 for a in actions if a["after_state"] == "closes this quarter")
        out.append({**inc, "actions": actions, "unowned": unowned, "overdue": overdue, "closed_by_plan": closed})
    return out


def scorecard(picks: list[str]) -> dict:
    rotations = _rotations(picks)
    paging = _paging(picks)
    dr = _dr(picks)
    incidents = _incidents(picks)
    slo = dict(OPERATIONS["slo"])
    reduction = 0
    for item, cut in (("alert-tuning", 20), ("oncall-alerting", 8), ("deploy-automation", 6), ("restore-drills", 4)):
        if item in picks:
            reduction += cut
    slo["error_budget_used_after_pct"] = max(20, slo["error_budget_used_pct"] - reduction)

    actions = [a for inc in incidents for a in inc["actions"]]
    unowned = sum(1 for a in actions if not a["owner"] and a["state"] != "done")
    overdue = sum(1 for a in actions if a["state"] == "overdue")
    open_actions = sum(1 for a in actions if a["state"] != "done")
    closed_by_plan = sum(1 for a in actions if a["after_state"] == "closes this quarter")

    gaps_today: list[str] = []
    gaps_closed: list[str] = []
    gaps_remaining: list[str] = []
    for r in rotations:
        if r["gap_today"]:
            label = f"on-call coverage: {r['name']} has {r['engineers']} engineers for {r['min_cover']} required"
            gaps_today.append(label)
            (gaps_closed if not r["gap_after"] else gaps_remaining).append(label)
    if paging["today"] > paging["target"]:
        label = f"alert noise: {paging['today']} pages a week against a target of {paging['target']}"
        gaps_today.append(label)
        (gaps_closed if paging["meets_target"] else gaps_remaining).append(label)
    if not dr["today"]["ready"]:
        label = "disaster recovery: readiness target not met (" + "; ".join(dr["today"]["reasons"]) + ")"
        gaps_today.append(label)
        (gaps_closed if dr["after"]["ready"] else gaps_remaining).append(label)
    if overdue:
        label = f"post-incident follow-through: {overdue} overdue action item(s) need dates reset today"
        gaps_today.append(label)
        gaps_remaining.append(label)
    if unowned:
        label = f"post-incident follow-through: {unowned} open action item(s) without an owner"
        gaps_today.append(label)
        gaps_remaining.append(label)

    return {
        "rotations": rotations,
        "paging": paging,
        "slo": slo,
        "dr": dr,
        "incidents": incidents,
        "follow_through": {"actions": len(actions), "open": open_actions, "overdue": overdue, "unowned": unowned, "closed_by_plan": closed_by_plan},
        "gaps_today": gaps_today,
        "gaps_closed": gaps_closed,
        "gaps_remaining": gaps_remaining,
    }


def _fmt_lead(hours: float) -> str:
    if hours >= 48:
        return f"{hours / 24:.1f} days"
    return f"{hours:.1f} hours"


def dora(picks: list[str]) -> dict:
    freq, lead, cfr, mttr = 2.0, 156.0, 24.0, 4.5
    moved: list[str] = []

    def name(i: str) -> str:
        moved.append(BY_ID[i]["name"])

    if "service-template" in picks:
        lead *= 0.8
        cfr *= 0.9
        name("service-template")
    if "pipeline-speed" in picks:
        lead *= 0.7
        name("pipeline-speed")
    if "gitops-delivery" in picks:
        freq = max(freq, 8.0)
        lead *= 0.5
        name("gitops-delivery")
    if "deploy-automation" in picks:
        freq *= 1.5
        cfr *= 0.6
        mttr *= 0.7
        name("deploy-automation")
    if "preview-envs" in picks:
        cfr *= 0.85
        name("preview-envs")
    if "migration-gate" in picks:
        cfr *= 0.8
        name("migration-gate")
    if "oncall-alerting" in picks:
        mttr *= 0.75
        freq *= 1.2
        name("oncall-alerting")
    if "alert-tuning" in picks:
        mttr *= 0.6
        name("alert-tuning")
    return {
        "metrics": [
            {"key": "deploy_frequency", "label": "Deploy frequency", "before": "2.0/week", "after": f"{freq:.1f}/week"},
            {"key": "lead_time", "label": "Change lead time", "before": _fmt_lead(156.0), "after": _fmt_lead(lead)},
            {"key": "change_failure_rate", "label": "Change failure rate", "before": "24%", "after": f"{cfr:.0f}%"},
            {"key": "mttr", "label": "Mean time to restore", "before": "4.5 hours", "after": f"{mttr:.1f} hours"},
        ],
        "moved_by": moved,
    }


def delivery_path(picks: list[str], change_id: str) -> dict:
    if change_id not in CHANGE_BY_ID:
        raise KeyError(change_id)
    c = CHANGE_BY_ID[change_id]
    steps: list[dict] = []

    def add(name: str, tool: str, ok: bool, pass_why: str, manual_why: str, needs: list[str], extra: str = "") -> None:
        steps.append(
            {
                "name": name,
                "tool": tool,
                "status": "pass" if ok else "manual",
                "why": pass_why if ok else manual_why,
                "needs": needs,
                "extra": extra,
            }
        )

    ci = _has(picks, "service-template", "pipeline-speed")
    add("Pull-request checks", "GitHub Actions",
        ci,
        "Ruff, tests and a container build run on every pull request" + (" with cached, sharded jobs" if "pipeline-speed" in picks else ""),
        "No golden-path checks; a pull request can merge without tests",
        [] if ci else ["service-template"])
    if c["needs_migration"]:
        add("Migration gate", "CI lint + staging rehearsal",
            "migration-gate" in picks,
            "Expand/contract shape and lock time are checked before the migration merges",
            "Migration is not linted; a long lock can stall session writes",
            [] if "migration-gate" in picks else ["migration-gate"])
    if c["needs_iac"]:
        add("Infrastructure plan", "Terraform plan + policy check",
            "terraform-platform" in picks,
            "Reviewed module change with a plan and policy check attached to the pull request",
            "Infrastructure is changed by hand; drift is not detected",
            [] if "terraform-platform" in picks else ["terraform-platform"])
    add("Sync to staging", "Argo CD + Helm",
        "gitops-delivery" in picks,
        "Argo CD syncs the reviewed commit to staging; the cluster state is the record",
        "Staging deploy is manual; nothing records what is actually deployed",
        [] if "gitops-delivery" in picks else ["gitops-delivery"])
    add("Staging smoke and SLO gate", "Synthetic session write/read + error-budget check",
        "oncall-alerting" in picks,
        "A session write/read smoke run and the SLO error budget must pass before promotion",
        "No SLO check before production; a bad release is caught by users",
        [] if "oncall-alerting" in picks else ["oncall-alerting"])
    g = "gitops-delivery" in picks
    da = "deploy-automation" in picks
    add("Production promotion", "Change record + Argo CD sync",
        g,
        "Approved change record and Argo CD sync" + (" with a 10% canary and automatic rollback on error-budget burn" if da else "; rollback is manual"),
        "Manual production deploy with no canary and no automatic rollback",
        [] if g else ["gitops-delivery"],
        "" if (not g or da) else "Progressive delivery would automate the canary and rollback.")
    if c["needs_migration"]:
        add("Migration completion", "Post-release job",
            "migration-gate" in picks,
            "The destructive step runs after the release window with a backup check",
            "Destructive migration is hand-run with no backup check",
            [] if "migration-gate" in picks else ["migration-gate"])
    dr_ok = "restore-drills" in picks and _has(picks, "gitops-delivery", "terraform-platform")
    dr_needs = []
    if "restore-drills" not in picks:
        dr_needs.append("restore-drills")
    if not _has(picks, "gitops-delivery", "terraform-platform"):
        dr_needs.append("gitops-delivery")
    add("Disaster-recovery sync check", "DR cluster sync + restore verification",
        dr_ok,
        "The DR cluster is synced from the same source and a restore has been verified",
        "DR path is not verified; a regional outage has no tested recovery",
        dr_needs)

    manual = [s for s in steps if s["status"] == "manual"]
    closes: list[str] = []
    for s in manual:
        for n in s["needs"]:
            if n not in closes:
                closes.append(n)
    return {
        "change": c,
        "steps": steps,
        "manual_steps": len(manual),
        "verdict": "fully automated" if not manual else "partly manual",
        "closes_with": [{"id": x, "name": BY_ID[x]["name"]} for x in closes],
    }
