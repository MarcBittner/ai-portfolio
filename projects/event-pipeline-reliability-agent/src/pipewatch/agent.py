"""The investigation loop. Code decides: it picks queries, tests hypotheses with
counterfactual comparisons and reads thresholds from skills. Every claim points at
the notebook cell that holds the evidence."""

from __future__ import annotations

import itertools
import time
from functools import lru_cache

from pipewatch import query, skills
from pipewatch.events import BASE_END, SCENARIOS, STAGES, WINDOW_END, generate

FAMILIES = (
    ("release-agent", ("producer_version", "infra_rev")),
    ("platform-agent", ("partition", "druid_node", "region")),
    ("workload-agent", ("project_id", "job")),
)
CAUSE_SKILL = {"bad_release": "schema-regression", "ingest_saturation": "druid-saturation",
               "partition_skew": "partition-skew", "noisy_project": "noisy-project",
               "infra_drift": "pulumi-drift", "replay_duplicates": "backfill-replay",
               "false_alarm": "alert-triage"}
DIM_CAUSE = {"producer_version": "bad_release", "druid_node": "ingest_saturation",
             "partition": "partition_skew", "project_id": "noisy_project",
             "infra_rev": "infra_drift", "job": "replay_duplicates"}
ACTION_TEXT = {
    "pin_producer": "Pin ingestion to the previous producer schema and replay the "
                    "dead-letter topic for {value}",
    "scale_consumers": "Add stream-processor consumers and rebalance partition {value}",
    "rebalance_tasks": "Drain Druid middle manager {value} and spread its ingestion tasks",
    "rate_limit_project": "Rate limit {value} at the collector",
    "pulumi_reconcile": "Reconcile {value} with the reviewed Pulumi program (refresh, "
                        "then up)",
    "pause_dag": "Pause {value} and dedupe the replayed window by event id",
}
PREVIEW = {
    "pin_producer": "~ ingest.producerSchema   sdk-3.8.1 => sdk-3.7.4\n"
                    "+ replay topic events-dlq -> events (idempotent, event_id key)",
    "scale_consumers": "~ kubernetes:apps/v1:Deployment stream-proc\n"
                       "    replicas: 6 => 10\n    reassign partition {value} across the group",
    "rebalance_tasks": "~ druid supervisor supervisor-events\n"
                       "    taskCount: 6 => 8\n    drain {value}: no new task assignment",
    "rate_limit_project": "+ collector:RateLimitRule {value}\n    requestsPerSecond: 200",
    "pulumi_reconcile": "$ pulumi refresh --diff   (shows the out-of-band change at {value})\n"
                        "$ pulumi up              (restores the reviewed program)",
    "pause_dag": "$ airflow dags pause {value}\n"
                 "~ mongo-sink: dedupe on event_id for the replayed window",
}
ROW_FLOOR = 0.02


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


def _where(stage: str, extra: list[dict] | None = None) -> list[dict]:
    return [{"col": "stage", "op": "=", "val": stage}, *(extra or [])]


def _floor(signal: str) -> float:
    return ROW_FLOOR if signal in query.RATES else 1.0


def pipeline_view(events: list[dict]) -> list[dict]:
    """Per stage: lag p95, drop rate and duplicate rate, baseline against incident."""
    out = []
    for st in STAGES:
        row = {"stage": st}
        for key, calc in (("lag_p95", "p95"), ("drop", "drop_rate"), ("dup", "dup_rate")):
            for w in ("baseline", "incident"):
                row[f"{key}_{w}"] = _val(_q(events, {"calc": calc, "window": w,
                                                     "where": _where(st)}))
        out.append(row)
    return out


def _stage_ratios(events, signal, confirm_min) -> list[dict]:
    rows = []
    for st in STAGES:
        b = _val(_q(events, {"calc": signal, "window": "baseline", "where": _where(st)}))
        i = _val(_q(events, {"calc": signal, "window": "incident", "where": _where(st)}))
        ratio = round(i / max(b, _floor(signal)), 2)
        rows.append({"stage": st, "baseline": b, "incident": i, "ratio": ratio,
                     "over": ratio >= confirm_min})
    return rows


def _test_candidate(events, stage, signal, slow_ms, dim, val, excluded, base_val, floor):
    """Compare the bad events with `dim = val` against the complement, both inside
    the incident window and with earlier claims already removed."""
    ex = [{"col": c, "op": "!=", "val": v} for c, v in excluded]
    spec_in = {"calc": signal, "window": "incident",
               "where": _where(stage, ex + [{"col": dim, "op": "=", "val": val}])}
    spec_out = {"calc": signal, "window": "incident",
                "where": _where(stage, ex + [{"col": dim, "op": "!=", "val": val}])}
    r_in, r_out = _q(events, spec_in), _q(events, spec_out)
    pool = query.select(events, query.validate({"window": "incident",
                                                "where": _where(stage, ex)}))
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


def _burn(events, stage, signal, slow_ms, window, budget) -> dict:
    lo, hi = query.WINDOWS[window]
    rows = [e for e in events if e["stage"] == stage and lo <= e["ts"] < hi]
    bad = sum(query.is_bad(e, signal, slow_ms) for e in rows)
    frac = bad / len(rows) if rows else 0.0
    return {"window": window, "n": len(rows), "bad": bad, "bad_fraction": round(frac, 4),
            "burn_rate": round(frac / budget, 2)}


def _page(burn_rate: float, confirmed: bool) -> str:
    page_at = skills.threshold("alert-triage", "page_burn", 10.0)
    ticket_at = skills.threshold("alert-triage", "ticket_burn", 2.0)
    if not confirmed:
        return "none"
    return "page" if burn_rate >= page_at else "ticket" if burn_rate >= ticket_at else "none"


def _policy(events, stage, signal, slow_ms, dim, value, skill_meta) -> list[dict]:
    pool = [e for e in events if e["stage"] == stage and e["ts"] >= BASE_END]
    share = sum(e[dim] == value for e in pool) / len(pool) if pool else 0.0
    cap = skills.threshold("alert-triage", "blast_max", 0.5)
    return [
        {"rule": "A change to production needs a human approval", "ok": True,
         "detail": "Held until someone approves; the decision is logged."},
        {"rule": f"Blast radius is at most {int(cap * 100)}% of {stage} traffic",
         "ok": share <= cap,
         "detail": f"{dim} = {value} is {int(share * 100)}% of {stage} traffic "
                   "in the incident window."},
        {"rule": "The runbook says the change can be reverted",
         "ok": str(skill_meta.get("reversible")).lower() == "yes",
         "detail": f"Runbook '{skill_meta['id']}' reversible: {skill_meta.get('reversible')}."},
    ]


def investigate(scenario_id: str, seed: int = 0) -> dict:
    sc = SCENARIOS[scenario_id]
    events = events_for(scenario_id, seed)
    nb = _Notebook()
    signal, svc = sc.alert_signal, sc.alert_stage
    triage = "alert-triage"
    confirm_min = skills.threshold(
        triage, "confirm_ratio_rate" if signal in query.RATES else "confirm_ratio_p95", 2.0)
    explain_min = skills.threshold(triage, "explain_min", 0.5)
    min_score = skills.threshold(triage, "min_contrast_score", 0.25)

    base_q = {"calc": signal, "window": "baseline", "where": _where(svc)}
    inc_q = {"calc": signal, "window": "incident", "where": _where(svc)}
    rb, ri = _q(events, base_q), _q(events, inc_q)
    base_val, inc_val = _val(rb), _val(ri)
    floor = _floor(signal)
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
    budget = skills.threshold(
        triage, "budget_rate" if signal in query.RATES else "budget_p95", 0.01)
    b_base = _burn(events, svc, signal, slow_ms, "baseline", budget)
    b_inc = _burn(events, svc, signal, slow_ms, "incident", budget)
    page = _page(b_inc["burn_rate"], confirmed)
    rule = {"page": "page on-call", "ticket": "open a ticket, do not page"}.get(page, "no page")
    c2 = nb.add("slo", f"SLO burn: {svc} {signal}",
                windows=[b_base, b_inc], budget=budget, page=page,
                finding=(f"Error budget burn is {b_inc['burn_rate']}x in the incident window "
                         f"(baseline {b_base['burn_rate']}x). Page rule from the runbook: "
                         f"{rule}."))

    stage_rows = _stage_ratios(events, signal, confirm_min)
    over = [r["stage"] for r in stage_rows if r["over"]]
    nb.add("pipeline", f"Blast radius: {signal} by pipeline stage", rows=stage_rows,
           finding=(f"Stages at or over {confirm_min}x baseline: "
                    f"{', '.join(over) if over else 'none'}; alerting stage is {svc}."))

    bu = query.contrast(events, svc, signal, slow_ms, top=len(query.DIMENSIONS))
    c4 = nb.add("contrast", f"Contrast: what is different about the bad {svc} events?",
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
                    if e["stage"] == svc and e["ts"] >= BASE_END)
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
                           if e["stage"] == svc and e["ts"] >= BASE_END)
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
        query_text = (f"{signal} {dim} {value} {cause} lag drops duplicates one {dim} "
                      f"mitigation")
        evidence = [c1["id"], c2["id"], c4["id"], claim["cell"]]
    else:
        cause, dim, value = "false_alarm", None, None
        query_text = "not confirmed false alarm no dimension separates bad events"
        evidence = [c1["id"], c2["id"], c4["id"]]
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
        "cause": cause, "stage": svc, "dimension": dim, "value": value,
        "confirmed": confirmed, "page": page,
        "explained": claim["explained"] if claim else 0.0,
        "skill": rec_skill, "evidence": evidence,
    }
    proposal = None
    if action_kind:
        policy = _policy(events, svc, signal, slow_ms, dim, value, skill_meta)
        proposal = {
            "kind": action_kind, "mutating": True, "status": "pending",
            "text": ACTION_TEXT[action_kind].format(stage=svc, value=value),
            "preview": PREVIEW[action_kind].format(value=value),
            "policy": policy, "policy_ok": all(p["ok"] for p in policy),
            "target": {"stage": svc, "dimension": dim, "value": value},
            "evidence": evidence, "skill": rec_skill,
        }
    conclusion["headline"] = _headline(sc, conclusion)
    return {"scenario": scenario_id, "seed": seed, "alert": {
        "stage": svc, "signal": signal, "text": sc.blurb},
        "pipeline": pipeline_view(events), "window": [BASE_END, WINDOW_END],
        "cells": nb.cells, "board": board, "conclusion": conclusion, "proposal": proposal,
        "created": int(time.time())}


def _headline(sc, c) -> str:
    if c["verdict"] == "no_action":
        return (f"Alert on {c['stage']} {sc.alert_signal} is not a real incident: no "
                "dimension separates the bad events from normal traffic. No page, no action.")
    pct = int(c["explained"] * 100)
    return (f"Cause: {c['cause'].replace('_', ' ')}. {c['dimension']} = {c['value']} at "
            f"{c['stage']} explains {pct}% of the bad events and the rest of the traffic "
            "is back to baseline.")
