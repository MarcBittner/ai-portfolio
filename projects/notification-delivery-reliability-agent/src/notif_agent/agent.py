"""The investigation loop. Code decides: it picks queries, tests hypotheses with
counterfactual comparisons and reads thresholds from skills. Every claim points at
the notebook cell that holds the evidence."""

from __future__ import annotations

import itertools
import time
from functools import lru_cache

from notif_agent import query, skills
from notif_agent.events import SCENARIOS, generate

FAMILIES = (
    ("release-agent", ("build_sha", "infra_rev")),
    ("platform-agent", ("pg_shard", "queue_partition", "region")),
    ("traffic-agent", ("tenant_id", "provider", "workflow")),
)
CAUSE_SKILL = {"bad_deploy": "bad-deploy", "db_saturation": "postgres-saturation",
               "provider_degradation": "provider-degradation",
               "queue_backlog": "queue-backlog", "noisy_tenant": "noisy-tenant",
               "infra_drift": "terraform-drift", "false_alarm": "alert-triage"}
DIM_CAUSE = {"build_sha": "bad_deploy", "pg_shard": "db_saturation",
             "provider": "provider_degradation", "queue_partition": "queue_backlog",
             "tenant_id": "noisy_tenant", "infra_rev": "infra_drift"}
ACTION_TEXT = {
    "rollback": "Roll back the {channel} workers to the previous build_sha",
    "failover_provider": "Fail {channel} over from {value} to the other provider",
    "rebalance_shard": "Move tenants off Postgres {value} and add a read replica",
    "scale_consumers": "Add queue consumers and rebalance partition {value}",
    "rate_limit_tenant": "Rate limit {value}",
    "revert_terraform": "Revert the last terraform apply ({value}) after a reviewed plan",
}


@lru_cache(maxsize=64)
def _events(scenario: str, seed: int) -> list[dict]:
    return generate(scenario, seed)


def events_for(scenario: str, seed: int = 0) -> list[dict]:
    return _events(scenario, seed)


class _Notebook:
    def __init__(self) -> None:
        self.cells: list[dict] = []
        self._n = itertools.count(1)

    def add(self, kind: str, title: str, **kw) -> dict:
        cell = {"id": f"c{next(self._n)}", "kind": kind, "title": title, **kw}
        self.cells.append(cell)
        return cell


def _q(events, spec):
    return query.run(events, spec)


def _val(res: dict) -> float:
    return res["rows"][0]["value"]


def _where(channel: str, extra: list[dict] | None = None) -> list[dict]:
    return [{"col": "channel", "op": "=", "val": channel}, *(extra or [])]


def _test_candidate(events, channel, signal, slow_ms, dim, val, excluded, base_val, floor):
    """Compare the bad events with `dim = val` against the complement, both inside
    the incident window and with earlier claims already removed."""
    ex = [{"col": c, "op": "!=", "val": v} for c, v in excluded]
    calc = signal
    spec_in = {"calc": calc, "window": "incident",
               "where": _where(channel, ex + [{"col": dim, "op": "=", "val": val}])}
    spec_out = {"calc": calc, "window": "incident",
                "where": _where(channel, ex + [{"col": dim, "op": "!=", "val": val}])}
    r_in, r_out = _q(events, spec_in), _q(events, spec_out)
    pool = [e for e in query.select(events, query.validate(
        {"window": "incident", "where": _where(channel, ex)}))]
    bad = [e for e in pool if query.is_bad(e, signal, slow_ms)]
    hit = [e for e in bad if e[dim] == val]
    explained = len(hit) / len(bad) if bad else 0.0
    inside, outside = _val(r_in), _val(r_out)
    return {
        "queries": [{"label": f"{dim} = {val}", "spec": spec_in, "result": r_in},
                    {"label": f"{dim} != {val}", "spec": spec_out, "result": r_out}],
        "inside": inside, "outside": outside, "n_inside": r_in["n"],
        "explained": round(explained, 3),
        "outside_vs_baseline": round(outside / max(base_val, floor), 2),
    }


def investigate(scenario_id: str, seed: int = 0) -> dict:
    sc = SCENARIOS[scenario_id]
    events = events_for(scenario_id, seed)
    nb = _Notebook()
    signal, svc = sc.alert_signal, sc.alert_channel
    triage = "alert-triage"
    confirm_min = skills.threshold(
        triage, "confirm_ratio_error_rate" if signal == "error_rate" else "confirm_ratio_p95",
        2.0)
    explain_min = skills.threshold(triage, "explain_min", 0.5)
    min_score = skills.threshold(triage, "min_contrast_score", 0.25)

    base_q = {"calc": signal, "window": "baseline", "where": _where(svc)}
    inc_q = {"calc": signal, "window": "incident", "where": _where(svc)}
    rb, ri = _q(events, base_q), _q(events, inc_q)
    base_val, inc_val = _val(rb), _val(ri)
    floor = 0.02 if signal == "error_rate" else 1.0
    ratio = round(inc_val / max(base_val, floor), 2)
    confirmed = ratio >= confirm_min
    c1 = nb.add("query", f"Confirm the alert: {svc} {signal}, baseline vs incident",
                queries=[{"label": "baseline", "spec": base_q, "result": rb},
                         {"label": "incident", "spec": inc_q, "result": ri}],
                finding=f"{signal} is {ratio}x baseline; the skill 'alert-triage' confirms "
                        f"at {confirm_min}x: {'confirmed' if confirmed else 'not confirmed'}.",
                ratio=ratio, threshold=confirm_min, skill=triage)

    slow_ms = _val(_q(events, {"calc": "p95", "window": "baseline", "where": _where(svc)})
                   ) * skills.threshold(triage, "slow_factor", 1.5)
    blast = {"calc": signal, "window": "incident", "group_by": ["channel"], "limit": 5}
    rr = _q(events, blast)
    top = rr["rows"][0]
    nb.add("query", f"Blast radius: {signal} by channel", queries=[
        {"label": "incident", "spec": blast, "result": rr}],
        finding=f"Worst channel is {top['channel']} ({top['value']}); "
                f"alerting channel is {svc}.")

    bu = query.contrast(events, svc, signal, slow_ms, top=len(query.DIMENSIONS))
    c3 = nb.add("contrast", f"Contrast: what is different about the bad {svc} events?",
                rows=bu, finding=(
                    f"Top dimension {bu[0]['dimension']} = {bu[0]['value']} "
                    f"(score {bu[0]['score']}, {int(bu[0]['share_bad'] * 100)}% of bad events "
                    f"vs {int(bu[0]['share_baseline'] * 100)}% of baseline)." if bu
                    else "No bad events in the window."))

    board, excluded, claim = [], [], None
    by_dim = {r["dimension"]: r for r in bu}
    order = sorted(FAMILIES, key=lambda f: -max(by_dim.get(d, {"score": 0})["score"]
                                                 for d in f[1]))
    total_bad = sum(query.is_bad(e, signal, slow_ms) for e in events
                    if e["channel"] == svc and e["ts"] >= 2400)
    for agent, dims in order:
        if not confirmed:
            board.append({"agent": agent, "state": "stood down", "cell": None,
                          "note": "The alert is not confirmed, so no hypothesis is "
                                  "claimed and nothing is tested."})
            continue
        pool = [e for e in events
                if all(e[c] != v for c, v in excluded)] if excluded else events
        ranked = query.contrast(pool, svc, signal, slow_ms, top=len(query.DIMENSIONS)) \
            if excluded else bu
        mine = [r for r in ranked if r["dimension"] in dims]
        if not mine:
            continue
        cand = mine[0]
        residual_bad = sum(query.is_bad(e, signal, slow_ms) for e in pool
                           if e["channel"] == svc and e["ts"] >= 2400)
        if claim and residual_bad < 0.15 * total_bad:
            board.append({"agent": agent, "state": "closed", "cell": None,
                          "note": f"Only {residual_bad} of {total_bad} bad events remain "
                                  f"after excluding {claim['dimension']} = {claim['value']}; "
                                  "nothing left to claim."})
            continue
        if cand["score"] < min_score:
            board.append({"agent": agent, "state": "refuted", "cell": None,
                          "note": f"Best candidate {cand['dimension']} = {cand['value']} "
                                  f"scores {cand['score']}, under the {min_score} minimum."})
            continue
        t = _test_candidate(events, svc, signal, slow_ms, cand["dimension"], cand["value"],
                            excluded, base_val, floor)
        cause = DIM_CAUSE.get(cand["dimension"], "unhealthy_component")
        sk_id = CAUSE_SKILL.get(cause)
        sk = skills.load().get(sk_id, {})
        ratio_min = float(sk.get("ratio_min") or 2.0)
        floor_out = max(t["outside"], floor)
        supported = (t["explained"] >= float(sk.get("explain_min") or explain_min)
                     and t["inside"] / floor_out >= ratio_min
                     and t["n_inside"] >= skills.threshold(triage, "min_events", 10)
                     and t["outside_vs_baseline"] <= 2.0 and sk_id is not None)
        cell = nb.add("test", f"{agent}: is it {cand['dimension']} = {cand['value']}?",
                      queries=t["queries"], agent=agent, candidate=cand, cause=cause,
                      finding=(f"{cand['dimension']} = {cand['value']}: {signal} "
                               f"{t['inside']} inside vs {t['outside']} outside; explains "
                               f"{int(t['explained'] * 100)}% of bad events, outside is "
                               f"{t['outside_vs_baseline']}x baseline. "
                               f"{'Supported' if supported else 'Refuted'} "
                               f"(skill {sk_id}: ratio >= {ratio_min}, explains >= "
                               f"{sk.get('explain_min') or explain_min})."),
                      supported=supported, skill=sk_id)
        board.append({"agent": agent, "state": "supported" if supported else "refuted",
                      "cell": cell["id"], "note": cell["finding"]})
        if supported and not claim:
            claim = {**cand, "cause": cause, "cell": cell["id"], "skill": sk_id,
                     "explained": t["explained"]}
            excluded.append((cand["dimension"], cand["value"]))

    if confirmed and claim:
        cause, dim, value = claim["cause"], claim["dimension"], claim["value"]
        query_text = (f"{signal} {dim} {value} {cause} errors latency one {dim} "
                      f"mitigation")
        evidence = [c1["id"], c3["id"], claim["cell"]]
    else:
        cause, dim, value = "false_alarm", None, None
        query_text = "not confirmed false alarm no dimension separates bad events"
        evidence = [c1["id"], c3["id"]]
    hits = skills.search(query_text, 3)
    rec_skill = hits[0]["skill"] if hits else triage
    rec_cell = nb.add("skill", "Runbook skills retrieved for this finding",
                      hits=[{k: h[k] for k in ("skill", "heading", "score")} for h in hits],
                      finding=(f"Best match: skill '{rec_skill}', section "
                               f"'{hits[0]['heading']}'." if hits else "No skill matched."))
    evidence.append(rec_cell["id"])
    skill_meta = skills.load()[rec_skill]
    action_kind = skill_meta.get("action") if cause != "false_alarm" else None
    conclusion = {
        "verdict": "action" if action_kind else "no_action",
        "cause": cause, "channel": svc, "dimension": dim, "value": value,
        "confirmed": confirmed,
        "explained": claim["explained"] if claim else 0.0,
        "skill": rec_skill, "evidence": evidence,
    }
    proposal = None
    if action_kind:
        proposal = {
            "kind": action_kind, "mutating": True, "status": "pending",
            "text": ACTION_TEXT[action_kind].format(channel=svc, value=value),
            "target": {"channel": svc, "dimension": dim, "value": value},
            "evidence": evidence, "skill": rec_skill,
        }
    conclusion["headline"] = _headline(sc, conclusion)
    return {"scenario": scenario_id, "seed": seed, "alert": {
        "channel": svc, "signal": signal, "text": sc.blurb},
        "cells": nb.cells, "board": board, "conclusion": conclusion, "proposal": proposal,
        "created": int(time.time())}


def _headline(sc, c) -> str:
    if c["verdict"] == "no_action":
        return (f"Alert on {c['channel']} {sc.alert_signal} is not a real incident: no "
                "dimension separates the bad events from normal traffic. No action.")
    pct = int(c["explained"] * 100)
    return (f"Cause: {c['cause'].replace('_', ' ')}. {c['dimension']} = {c['value']} on "
            f"{c['channel']} explains {pct}% of the bad events and the rest of the traffic "
            "is back to baseline.")
