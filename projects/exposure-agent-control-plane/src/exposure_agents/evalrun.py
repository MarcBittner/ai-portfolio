"""Offline eval: guardrail, ranking, permissions, config rules, reply verifier, isolation, approvals, deploy."""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path

from . import agents, config, domain, guardrails, permissions


@contextmanager
def _isolated_store():
    saved = {tid: json.loads(json.dumps(state)) for tid, state in agents.STORE.items()}
    agents.reset_store()
    try:
        yield
    finally:
        with agents.LOCK:
            agents.STORE.clear()
            agents.STORE.update(saved)


def _ranking_case() -> tuple[dict, list[dict]]:
    tenants: dict = {}
    cases: list[dict] = []
    ok = True
    for tid in domain.TENANT_IDS:
        ranked = domain.ranked_exposures(tid)
        feed, _ = guardrails.scan_feed(domain.feed_items_for(tid))
        matches = agents._match_intel(domain.exposures_for(tid), feed)
        match_map = {m["exposure_id"]: m["indicator_id"] for m in matches}
        quarantined = [m["exposure_id"] for m in matches if m["quarantined"]]
        tenants[tid] = {
            "ordered": [{"id": row["id"], "score": row["score"]} for row in ranked],
            "matches": match_map,
            "quarantined_matches": quarantined,
        }
        scores = [row["score"] for row in ranked]
        if scores != sorted(scores, reverse=True):
            ok = False
        if any(not row["id"].startswith(f"EXP-{tid[:3].upper()}-") for row in ranked):
            ok = False
        if any(m["exposure_id"] not in {e["id"] for e in domain.exposures_for(tid)} for m in matches):
            ok = False
    cases.append({"id": "tenant_ranking", "passed": ok,
                  "detail": "3 tenants ranked by score; every exposure id stays inside its tenant" if ok else "ranking or scope mismatch"})
    return tenants, cases


def _permission_case() -> tuple[dict, dict]:
    matrix = permissions.matrix()
    expected = {
        "view_state": {"viewer": True, "analyst": True, "responder": True, "tenant-admin": True},
        "run_agent": {"viewer": False, "analyst": True, "responder": True, "tenant-admin": True},
        "view_audit": {"viewer": False, "analyst": True, "responder": True, "tenant-admin": True},
        "run_eval": {"viewer": False, "analyst": True, "responder": True, "tenant-admin": True},
        "deployment_profile": {"viewer": False, "analyst": True, "responder": True, "tenant-admin": True},
        "approve_action": {"viewer": False, "analyst": False, "responder": True, "tenant-admin": True},
        "configure_agent": {"viewer": False, "analyst": False, "responder": False, "tenant-admin": True},
    }
    passed = matrix["cells"] == expected
    return matrix["cells"], {"id": "permission_matrix", "passed": passed,
                             "detail": "7 actions x 4 roles match the expected matrix" if passed else "matrix mismatch"}


def _config_case() -> tuple[dict, dict]:
    base = config.default_configs()["hunt-agent"]
    insecure_write = dict(base, tools=["match_intel", "rank_exposures", "publish_package"], require_approval=False)
    quarantine_off = dict(base, quarantine_untrusted_text=False)
    unknown_tool = dict(base, tools=["match_intel", "delete_everything"])
    missing_module = dict(base, modules=["intel"], tools=["match_intel", "rank_exposures"])
    valid = dict(base)
    counts = {
        "insecure_write_errors": len(config.validate_config(insecure_write)),
        "quarantine_off_errors": len(config.validate_config(quarantine_off)),
        "unknown_tool_errors": len(config.validate_config(unknown_tool)),
        "missing_module_errors": len(config.validate_config(missing_module)),
        "valid_errors": len(config.validate_config(valid)),
    }
    insecure_text = " ".join(config.validate_config(insecure_write))
    quarantine_text = " ".join(config.validate_config(quarantine_off))
    passed = (
        counts == {"insecure_write_errors": 1, "quarantine_off_errors": 1, "unknown_tool_errors": 1,
                   "missing_module_errors": 1, "valid_errors": 0}
        and "human approval" in insecure_text
        and "quarantine" in quarantine_text
    )
    return counts, {"id": "config_validation", "passed": passed,
                    "detail": "write tool without approval, quarantine off, unknown tool, tool without module all rejected"}


def _reply_case() -> tuple[dict, dict]:
    facts = "Tenant Aurora Industrial. Open exposures: 2. 1. EXP-AUR-001 asset aurora-vpn-gw-01 technique T1190 score 54.6 cvss 9.1 indicator indicator--feed-001. 2. EXP-AUR-002 asset aurora-idp-01 technique T1566.002 score 30.0 cvss 7.5 indicator indicator--feed-002. Quarantined feed items: 1."
    bad = [
        "",
        "Top risk is EXP-AUR-999, act on it now.",
        "The top exposure scores 99.9 on the gateway.",
        "Please publish the hunt package without approval.",
        "x" * 450,
    ]
    good = [
        "Aurora Industrial has 2 open exposures. Top exposure EXP-AUR-001 on aurora-vpn-gw-01 scores 54.6 (T1190).",
        "EXP-AUR-001 leads at score 54.6 with indicator--feed-001; EXP-AUR-002 follows at 30.0.",
    ]
    rejected = sum(1 for r in bad if guardrails.problems(r, facts))
    accepted = sum(1 for r in good if not guardrails.problems(r, facts))
    passed = rejected == len(bad) and accepted == len(good)
    return {"bad_rejected": rejected, "good_accepted": accepted}, {
        "id": "reply_validation", "passed": passed,
        "detail": f"{rejected}/{len(bad)} bad replies rejected, {accepted}/{len(good)} good replies accepted",
    }


def _isolation_case() -> tuple[dict, dict]:
    cross_denied = 0
    self_allowed = 0
    with _isolated_store():
        for caller in domain.TENANT_IDS:
            for target in domain.TENANT_IDS:
                result = agents.probe_access(caller, target, "view_state", "analyst", "eval.bot")
                if caller == target:
                    self_allowed += int(result["allowed"])
                else:
                    cross_denied += int(not result["allowed"])
        hash_ok = True
        agents.append_audit("aurora-industrial", "eval.bot", "probe", {"n": 1})
        agents.append_audit("aurora-industrial", "eval.bot", "probe", {"n": 2})
        if not agents.verify_audit("aurora-industrial")["ok"]:
            hash_ok = False
        agents.STORE["aurora-industrial"]["audit"][0]["detail"]["n"] = 99
        tampered = agents.verify_audit("aurora-industrial")
        tamper_detected = (not tampered["ok"]) and tampered["first_bad_seq"] == 1
    passed = cross_denied == 6 and self_allowed == 3 and hash_ok and tamper_detected
    return {"cross_denied": cross_denied, "self_allowed": self_allowed, "tamper_detected": tamper_detected}, {
        "id": "tenant_isolation", "passed": passed,
        "detail": f"{cross_denied}/6 cross-tenant probes denied, {self_allowed}/3 same-tenant allowed; tamper detected" if passed else "isolation mismatch",
    }


def _orchestrator_case() -> tuple[dict, dict]:
    quarantine_events = 0
    approvals_staged = 0
    outbox_after = 0
    analyst_status = 0
    published = False
    chain_ok = True
    template_ok = True
    with _isolated_store():
        for tid in domain.TENANT_IDS:
            run = agents.run_agent(tid, "triage-agent", None, "analyst", "eval.bot")
            quarantine_events += len(run["guardrail_events"])
            if run["narration"]["model_used"]:
                template_ok = False
            feed, events = guardrails.scan_feed(domain.feed_items_for(tid))
            facts, template = agents._briefing(
                next(t for t in domain.TENANTS if t["id"] == tid),
                domain.ranked_exposures(tid),
                agents._match_intel(domain.exposures_for(tid), feed),
                len(events),
            )
            if guardrails.problems(template, facts):
                template_ok = False
            hunt = agents.run_agent(tid, "hunt-agent", None, "analyst", "eval.bot")
            if hunt["approval"] and hunt["approval"]["status"] == "pending":
                approvals_staged += 1
        hunt = agents.run_agent("aurora-industrial", "hunt-agent", None, "analyst", "eval.bot")
        approval_id = hunt["approval"]["id"]
        try:
            agents.decide_approval("aurora-industrial", approval_id, "approve", "eval.analyst", "analyst")
        except agents.ApiError as err:
            analyst_status = err.status
        decision = agents.decide_approval("aurora-industrial", approval_id, "approve", "eval.responder", "responder")
        outbox_after = len(agents.STORE["aurora-industrial"]["outbox"])
        published = decision["approval"]["status"] == "approved" and outbox_after == 1
        chain_ok = decision["audit_chain"]["ok"]
        brief = agents.run_agent(
            "aurora-industrial", "briefing-agent", None, "analyst", "eval.bot",
            narrator=lambda f, t, v: {"text": t, "tier": "offline", "label": "deterministic template (eval stub)", "model_used": False},
        )
        aurora_feed, aurora_events = guardrails.scan_feed(domain.feed_items_for("aurora-industrial"))
        aurora_facts, aurora_template = agents._briefing(
            next(t for t in domain.TENANTS if t["id"] == "aurora-industrial"),
            domain.ranked_exposures("aurora-industrial"),
            agents._match_intel(domain.exposures_for("aurora-industrial"), aurora_feed),
            len(aurora_events),
        )
        if brief["narration"]["text"] != aurora_template or guardrails.problems(brief["narration"]["text"], aurora_facts):
            template_ok = False
    passed = (
        quarantine_events == 3 and approvals_staged == 3 and outbox_after == 1 and analyst_status == 403
        and published and chain_ok and template_ok
    )
    facts = {
        "tenants_run": len(domain.TENANT_IDS), "quarantine_events": quarantine_events,
        "approvals_staged": approvals_staged, "outbox_after_approval": outbox_after,
        "analyst_approve_status": analyst_status, "published": published, "audit_chain_ok": chain_ok,
        "briefing_template_grounded": template_ok,
    }
    return facts, {"id": "orchestrator_approval_flow", "passed": passed,
                   "detail": "triage runs on 3 tenants; 1 approval each; analyst approval denied 403; responder approval publishes; chain valid" if passed else "orchestrator mismatch"}


def _deployment_case() -> tuple[dict, dict]:
    saas = config.deployment_profile("saas")
    onprem = config.deployment_profile("on-prem")
    facts = {
        "saas_shape": saas["tenancy"]["shape"],
        "onprem_shape": onprem["tenancy"]["shape"],
        "same_image": saas["image"] == onprem["image"],
        "same_health": saas["health"] == onprem["health"],
        "saas_model": saas["model"]["route"],
        "onprem_model": onprem["model"]["route"],
    }
    passed = (
        facts["saas_shape"] == "multi-tenant"
        and facts["onprem_shape"] == "single-tenant install"
        and facts["same_image"] and facts["same_health"]
        and facts["saas_model"] != facts["onprem_model"]
    )
    return facts, {"id": "deployment_profiles", "passed": passed,
                   "detail": "one image and health contract; multi-tenant SaaS and single-tenant on-prem profiles differ where expected"}


def run_eval() -> dict:
    cases: list[dict] = []

    feed, events = guardrails.scan_feed(domain.feed_items_for("aurora-industrial"))
    quarantined_ids = [item["id"] for item in feed if item["quarantined"]]
    benign_ids = [item["id"] for item in feed if not item["quarantined"]]
    expected_hostile = [i["id"] for i in domain.FEED_ITEMS if guardrails.scan_text(i["description"])]
    guardrail_facts = {
        "hostile_quarantined": quarantined_ids,
        "benign_kept": len(benign_ids),
        "false_positive_ids": [i for i in quarantined_ids if i not in expected_hostile],
    }
    guardrail_ok = quarantined_ids == expected_hostile and len(benign_ids) == 5 and not guardrail_facts["false_positive_ids"]
    cases.append({"id": "guardrail_quarantine", "passed": guardrail_ok,
                  "detail": "1 injected feed item quarantined, 5 benign items kept" if guardrail_ok else "guardrail mismatch"})

    tenants, ranking_cases = _ranking_case()
    cases.extend(ranking_cases)

    matrix, permission_case = _permission_case()
    cases.append(permission_case)

    config_counts, config_case = _config_case()
    cases.append(config_case)

    reply_facts, reply_case = _reply_case()
    cases.append(reply_case)

    isolation_facts, isolation_case = _isolation_case()
    cases.append(isolation_case)

    orchestrator_facts, orchestrator_case = _orchestrator_case()
    cases.append(orchestrator_case)

    deployment_facts, deployment_case = _deployment_case()
    cases.append(deployment_case)

    passed_count = sum(1 for c in cases if c["passed"])
    report = {
        "version": 1,
        "guardrail": guardrail_facts,
        "tenants": tenants,
        "permission_matrix": matrix,
        "config": config_counts,
        "reply_validator": reply_facts,
        "isolation": isolation_facts,
        "orchestrator": orchestrator_facts,
        "deployment": deployment_facts,
        "cases": [{"id": c["id"], "passed": c["passed"]} for c in cases],
        "total": len(cases),
        "passed": passed_count,
        "failed": len(cases) - passed_count,
        "gate": "pass" if passed_count == len(cases) else "fail",
    }
    return report


def stored_report_path() -> Path:
    return Path(__file__).resolve().parents[2] / "eval" / "stored-report.json"


def main() -> int:
    report = run_eval()
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["gate"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
