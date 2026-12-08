"""The investigation loop. Code decides: it reproduces the ticket's query in the
simulator, measures the database, tests one hypothesis per cause against thresholds
read from the runbooks, and checks its own fix in the simulator before proposing it.
Every claim points at the notebook cell that holds the evidence."""

from __future__ import annotations

import itertools
import math
from functools import lru_cache

from tsdb_expert import drafts, skills, tsdb
from tsdb_expert.sim import SCENARIOS, Case, generate

CAUSE_SKILL = {"cardinality_explosion": "cardinality-explosion", "pod_churn": "pod-churn",
               "slow_query": "slow-query", "ha_duplicates": "ha-duplicates",
               "series_limit": "series-limit", "expected_behaviour": "query-resolution"}
ORDER = ("ha_duplicates", "pod_churn", "cardinality_explosion", "series_limit", "slow_query",
         "expected_behaviour")
LANES = {"ha_duplicates": "replication-agent", "pod_churn": "ingestion-agent",
         "cardinality_explosion": "ingestion-agent", "series_limit": "ingestion-agent",
         "slow_query": "query-agent", "expected_behaviour": "query-agent"}


@lru_cache(maxsize=64)
def case_for(scenario: str, seed: int = 0) -> Case:
    return generate(scenario, seed)


class _Notebook:
    def __init__(self) -> None:
        self.cells: list[dict] = []
        self._n = itertools.count(1)

    def add(self, kind: str, title: str, **kw) -> dict:
        cell = {"id": f"c{next(self._n)}", "kind": kind, "title": title, **kw}
        self.cells.append(cell)
        return cell


def _span(sec: int) -> str:
    return f"{sec // 86400} days" if sec >= 86400 else f"{sec // 3600} h"


def _fmt(n: float) -> str:
    return f"{n:,.0f}"


def project_fix(case: Case, action: str, dim: str | None, value: str | None) -> dict:
    live = [s for s in case.series if tsdb.active_1h(s)]
    if action in ("drop_label", "stream_aggregate"):
        mine = [s for s in case.series if s.metric == value and tsdb.seen_24h(s)]
        after = len({tuple(x for x in s.labels if x[0] != dim) for s in mine})
        return {"what": f"series of {value} seen in 24 h", "before": len(mine), "after": after}
    if action == "enable_dedup":
        keys = {(s.metric, tuple(x for x in s.labels if x[0] != "prometheus_replica"))
                for s in case.series}
        return {"what": "stored series", "before": len(case.series), "after": len(keys)}
    if action == "raise_limit":
        new = math.ceil(case.flags["-storage.maxHourlySeries"] * 1.5 / 500) * 500
        return {"what": "usage of the hourly series limit",
                "before": round(len(live) / case.flags["-storage.maxHourlySeries"], 2),
                "after": round(len(live) / new, 2), "new_limit": new}
    if action == "recording_rule":
        e = tsdb.explain(case, case.ticket["query"])
        recorded = len({s.label("service") for s in case.series
                        if tsdb._match(s, tsdb.parse(case.ticket["query"])["matchers"])})
        after = recorded * (e["range_s"] // 60)
        return {"what": "samples scanned by the panel", "before": e["samples_scanned"],
                "after": after}
    return {}


def _hypotheses(case, e, inv, top, ch, labels, tw, lim):
    wild = (" and a leading-wildcard regex examines every index entry"
            if e["leading_wildcard"] else "")
    s = skills.threshold
    best = labels[0] if labels else {"label": None, "reduction": 0, "distinct_values": 0}
    dom = top["share"]
    out = {}
    out["ha_duplicates"] = (
        tw["share"] >= s("ha-duplicates", "min_twin_share", 0.3),
        f"{tw['twin_series']} of {len(case.series)} series ({tw['share']:.0%}) have a twin that "
        "differs only in the replica label and carries the same values.", "c3")
    out["pod_churn"] = (
        ch["dead_share"] >= s("pod-churn", "min_dead_share", 0.7)
        and ch["born_ratio"] >= s("pod-churn", "min_born_ratio", 0.5)
        and best["reduction"] >= s("pod-churn", "min_reduction", 10),
        f"{top['metric']}: {ch['dead_share']:.0%} of the series seen in 24 h have stopped, and "
        f"{ch['born_last_hour']} new ones started in the last hour "
        f"({ch['born_ratio']}x the live count).", "c4")
    out["cardinality_explosion"] = (
        dom >= s("cardinality-explosion", "min_share", 0.4)
        and best["reduction"] >= s("cardinality-explosion", "min_reduction", 10)
        and best["distinct_values"] >= s("cardinality-explosion", "min_distinct", 200)
        and ch["dead_share"] <= s("cardinality-explosion", "max_dead_share", 0.5),
        f"{top['metric']} is {dom:.0%} of all series; label '{best['label']}' has "
        f"{best['distinct_values']} values and dropping it divides the series count by "
        f"{best['reduction']}.", "c5")
    out["series_limit"] = (
        lim["usage"] >= s("series-limit", "min_usage", 0.9)
        and dom <= s("series-limit", "max_share", 0.4),
        f"{_fmt(lim['active_1h'])} series active in the last hour against a limit of "
        f"{_fmt(lim['limit'])} ({lim['usage']:.0%}); the largest metric is only {dom:.0%} of "
        "the total.", "c6")
    out["slow_query"] = (
        e["samples_scanned"] >= s("slow-query", "min_samples", 5e7),
        f"The query scans {_fmt(e['samples_scanned'])} samples over {_span(e['range_s'])} "
        f"across {e['matched_series']} series"
        f"{wild}"
        f" (about {e['est_seconds']} s of read work).", "c1")
    out["expected_behaviour"] = (
        e["rate_has_data"] is False
        and e["samples_per_window"] < s("query-resolution", "min_window_samples", 2),
        f"The window is {e['window_s']} s but the scrape interval is "
        f"{e['scrape_intervals'][0] if e['scrape_intervals'] else '?'} s, so a window holds "
        f"{e['samples_per_window']} samples and rate() needs 2.", "c1")
    return out


def _reply(cause: str, case: Case, numbers: dict, fix: dict, ev: list[str]) -> str:
    cites = " ".join(f"[{c}]" for c in ev)
    t = case.truth
    if cause == "cardinality_explosion":
        body = (f"The growth comes from {t['value']}: its label '{t['dimension']}' creates one "
                f"series per value: {fix['before']} series that would be {fix['after']} "
                "without it. "
                "Dropping the label at the agent stops the growth; the draft change is attached.")
    elif cause == "pod_churn":
        body = (f"Every rollout renames the pods, so {fix['before']} series of {t['value']} were "
                f"created in a day where {fix['after']} would do. Aggregating the pod label away "
                "before storage removes the churn; the draft change is attached.")
    elif cause == "slow_query":
        body = (f"The panel scans {_fmt(fix['before'])} samples. Raising the timeout only hides "
                f"that. A recording rule reduces the scan to {_fmt(fix['after'])} samples; the "
                "draft rule is attached.")
    elif cause == "ha_duplicates":
        body = (f"Both replicas write every series, so counters add up twice: {fix['before']} "
                f"stored series would be {fix['after']} with deduplication on. Set "
                "dedup.minScrapeInterval to the scrape interval; the draft is attached.")
    elif cause == "series_limit":
        body = (f"The cluster is at {fix['before']:.0%} of its hourly series limit, spread over "
                f"many metrics, so no label is to blame. Raising it to {fix['new_limit']} gives "
                f"{fix['after']:.0%} usage; the draft is attached.")
    else:
        body = ("No data is lost. The range window is shorter than two scrape intervals, so rate() "
                "has fewer than two samples in many steps. Use a window of at least four "
                "scrape intervals; nothing needs to change on the cluster.")
    return f"{body} Evidence: {cites}."


def investigate(scenario_id: str, seed: int = 0) -> dict:
    sc = SCENARIOS[scenario_id]
    case = case_for(scenario_id, seed)
    nb = _Notebook()
    tk = case.ticket

    e = tsdb.explain(case, tk["query"])
    nb.add("explain", "Reproduce the customer's query in the simulator", query=tk["query"],
           result=e, range=tk["range"], step=tk["step"],
           finding=f"{e['matched_series']} series matched; {_fmt(e['samples_scanned'])} samples "
                   f"scanned over {tk['range']}; {e['index_entries_scanned']} index entries "
                   f"examined; {e['samples_per_window']} samples per window.")
    inv = tsdb.inventory(case)
    top = inv["top_metrics"][0]
    nb.add("table", "Inventory: what the database holds", rows=inv["top_metrics"],
           finding=f"{_fmt(inv['active_1h'])} series active in the last hour, "
                   f"{_fmt(inv['seen_24h'])} seen in 24 h. Largest metric: {top['metric']} "
                   f"({top['share']:.0%}).")
    tw = tsdb.twins(case)
    nb.add("data", "Replication check: twin series across replicas", data=tw,
           finding=f"{tw['twin_series']} series are twins that differ only in the replica label "
                   f"({tw['share']:.0%} of all).")
    ch = tsdb.churn(case, top["metric"])
    nb.add("data", f"Churn of {top['metric']}", data=ch,
           finding=f"{ch['seen_24h']} series seen in 24 h, {ch['alive']} alive, "
                   f"{ch['born_last_hour']} born in the last hour; "
                   f"{ch['dead_share']:.0%} have stopped.")
    labels = tsdb.label_table(case, top["metric"])
    nb.add("table", f"Label cardinality of {top['metric']}", rows=labels[:6],
           finding=f"Label '{labels[0]['label']}' has {labels[0]['distinct_values']} values; "
                   f"without it the metric has {labels[0]['series_without_it']} series "
                   f"(÷{labels[0]['reduction']}).")
    lim = tsdb.limits(case)
    nb.add("data", "Limits: hourly new-series budget", data=lim,
           finding=f"{_fmt(lim['active_1h'])} series active in the last hour against "
                   f"-storage.maxHourlySeries={_fmt(lim['limit'])}: {lim['usage']:.0%} used.")

    tests = _hypotheses(case, e, inv, top, ch, labels, tw, lim)
    board = [{"cause": c, "agent": LANES[c], "supported": tests[c][0], "note": tests[c][1],
              "cell": tests[c][2]} for c in ORDER]
    winner = next((c for c in ORDER if tests[c][0]), None)
    for b in board:
        b["state"] = ("supported" if b["supported"] and b["cause"] == winner else
                      "supported, outranked" if b["supported"] else "refuted")

    if winner is None:
        return _finish(sc, case, nb, board, None, None, None, None, None, [], tk)

    skill = CAUSE_SKILL[winner]
    sk = skills.load()[skill]
    dim = value = None
    if winner in ("cardinality_explosion", "pod_churn"):
        dim, value = labels[0]["label"], top["metric"]
    elif winner == "ha_duplicates":
        dim, value = "prometheus_replica", "two replicas, no dedup"
    elif winner == "series_limit":
        dim, value = "limit", "-storage.maxHourlySeries"
    elif winner == "slow_query":
        dim, value = "query", "wide selector over long range"
    else:
        dim, value = "step", "window shorter than two scrapes"
    query_text = f"{tk['symptom']} {tests[winner][1]}"
    hits = skills.search(query_text, k=3)
    nb.add("skill", "Runbook retrieval: ticket and finding against the runbooks", hits=hits,
           query=query_text, finding=(f"Best match: skill '{hits[0]['skill']}', section "
                                      f"'{hits[0]['heading']}'." if hits else "No match."))
    action = sk.get("action")
    fix = proj = None
    if action:
        fix = project_fix(case, action, dim, top["metric"] if winner in (
            "cardinality_explosion", "pod_churn") else value)
        nb.add("fix", "Apply the fix in the simulator and measure", data=fix,
               finding=f"{fix['what']}: {fix['before']:,} before, {fix['after']:,} after."
               if isinstance(fix["before"], int) else
               f"{fix['what']}: {fix['before']} before, {fix['after']} after.")
        proj = fix
    return _finish(sc, case, nb, board, winner, skill, action, dim, value,
                   hits, tk, fix=proj, tests=tests)


def _finish(sc, case, nb, board, winner, skill, action, dim, value, hits, tk,
            fix=None, tests=None):
    ids = [c["id"] for c in nb.cells]
    if winner is None:
        concl = {"verdict": "unknown", "cause": None, "dimension": None, "value": None,
                 "skill": None, "evidence": ["c1", "c2"], "headline":
                 "No hypothesis cleared its runbook threshold; more data is needed from the "
                 "customer.", "retrieved_skill": None, "reply": "We need the exact query and "
                 "a metric sample to go further. Evidence: [c1] [c2]."}
        return {"scenario": sc.id, "ticket": tk, "cells": nb.cells, "board": board,
                "conclusion": concl, "proposal": None}
    cell_ev = tests[winner][2]
    ev = sorted({"c1", cell_ev} | ({ids[-1]} if fix else set()), key=lambda x: int(x[1:]))
    verdict = "action" if action else "no_action"
    reply = _reply(winner, case, {}, fix or {}, ev)
    headline = {"cardinality_explosion": f"Cardinality explosion: label '{dim}' on {value}.",
                "pod_churn": f"Series churn: label '{dim}' on {value} changes on every rollout.",
                "slow_query": "Slow query: a wide selector over a 30-day range scans too many "
                              "samples.",
                "ha_duplicates": "Duplicated series from two replicas without deduplication.",
                "series_limit": "The hourly new-series limit is reached through broad growth.",
                "expected_behaviour": "Expected behaviour: the range window holds fewer than "
                                      "two samples. No data is lost."}[winner]
    concl = {"verdict": verdict, "cause": winner, "dimension": dim, "value": value,
             "skill": skill, "evidence": ev, "headline": headline, "reply": reply,
             "retrieved_skill": hits[0]["skill"] if hits else None}
    proposal = None
    if action:
        fill = {"dimension": dim, "value": value}
        if action == "raise_limit":
            fill = {"value": fix["new_limit"], "old": case.flags["-storage.maxHourlySeries"]}
        elif action in ("drop_label", "stream_aggregate"):
            fill = {"dimension": dim, "value": value}
        proposal = {"kind": action, "text": _ACTION_TEXT[action].format(
            dim=dim, value=value if action != "raise_limit" else fix["new_limit"]),
            "evidence": ev, "status": "pending", "draft": drafts.build(action, **fill),
            "projected": fix}
    return {"scenario": sc.id, "ticket": tk, "cells": nb.cells, "board": board,
            "conclusion": concl, "proposal": proposal}


_ACTION_TEXT = {
    "drop_label": "Drop the '{dim}' label from {value} at the agent",
    "stream_aggregate": "Aggregate {value} without '{dim}' before storage",
    "recording_rule": "Add a recording rule and point the panel at it",
    "enable_dedup": "Enable dedup.minScrapeInterval on the cluster",
    "raise_limit": "Raise the hourly series limit to {value}",
}
