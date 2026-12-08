"""Replay an outage tick by tick, resolve evidence ids and grade against the stored truth."""

from __future__ import annotations

from statistics import median

from replay.analysis import ALL_KINDS, analyze
from replay.scenarios import SCENARIOS, TICKS, generate, norm


def resolve(inc: dict, ids: list[str]) -> list[dict]:
    index = {}
    for c in inc["changes"]:
        index[c["id"]] = {"id": c["id"], "kind": "change", "t": c["t"],
                          "text": f"{c['kind']} on {c['svc']}: {c['desc']}"}
    for e in inc["logs"]:
        if e["id"] in ids:
            index[e["id"]] = {"id": e["id"], "kind": "log", "t": e["t"],
                              "text": f"{e['svc']} {e['level']} {e['msg']}"}
    for s in inc["spans"]:
        if s["id"] in ids:
            index[s["id"]] = {"id": s["id"], "kind": "span", "t": s["t"],
                              "text": f"{s['src']} -> {s['dst']} took {s['dur']} ms ({s['status']})"}
    out = []
    for i in ids:
        item = dict(index[i])
        item["minute"] = round((item.pop("t") - inc["alert"]) / 60, 1)
        out.append(item)
    return out


def _relevant(inc: dict, item: dict) -> bool:
    gold = inc["gold"]
    if item["kind"] == "change":
        return item["id"] == gold["change"]
    if item["kind"] == "log":
        raw = next(e for e in inc["logs"] if e["id"] == item["id"])
        return norm(raw["msg"]) in gold["templates"]
    raw = next(s for s in inc["spans"] if s["id"] == item["id"])
    return raw["src"] in gold["services"] and raw["dst"] in gold["services"]


def grade(inc: dict, ticks: list[dict]) -> dict:
    gold = inc["gold"]
    sc = SCENARIOS[inc["scenario"]]
    wrong = [t["minutes"] for t in ticks if t["verdict"] == "cause"
             and t["top"]["change"] != gold["change"]]
    if gold["change"] is None:
        ok = all(t["verdict"] == "abstain" for t in ticks)
        return {"correct": ok, "minutes_to_correct": 0 if ok else None, "false_cause_at": wrong,
                "manual_minutes": sc.manual_minutes, "recall": None, "precision": None,
                "note": "Correct answer is to abstain: nothing changed and no new error pattern."}
    first = next((t for t in ticks if t["verdict"] == "cause"
                  and t["top"]["change"] == gold["change"]), None)
    card = {"correct": first is not None, "false_cause_at": wrong,
            "minutes_to_correct": first["minutes"] if first else None,
            "manual_minutes": sc.manual_minutes, "recall": None, "precision": None}
    if first:
        items = resolve(inc, first["top"]["evidence"])
        cited = {e["id"] for e in items if e["kind"] == "log"}
        got = {next(x for x in inc["logs"] if x["id"] == i)["msg"] for i in cited}
        hit = {norm(m) for m in got} & set(gold["templates"])
        card["recall"] = round(len(hit) / len(gold["templates"]), 2)
        card["precision"] = round(sum(_relevant(inc, e) for e in items) / len(items), 2)
    return card


def run(scenario: str, seed: int = 0, kinds=ALL_KINDS) -> dict:
    inc = generate(scenario, seed)
    ticks = []
    for m in TICKS:
        a = analyze(inc, m, kinds)
        for h in a["hypotheses"]:
            h["evidence_items"] = resolve(inc, h["evidence"])
        a["slow_edges"] = [{**e, "worst_item": resolve(inc, [e["worst"]])[0]} for e in a["slow_edges"]]
        ticks.append(a)
    sc = SCENARIOS[scenario]
    return {"scenario": scenario, "seed": seed, "title": sc.title, "blurb": sc.blurb,
            "alert_text": sc.blurb, "stack": sc.stack,
            "timeline": {"onset_s": inc["onset"], "alert_s": inc["alert"]},
            "changes": [{"id": c["id"], "kind": c["kind"], "svc": c["svc"], "desc": c["desc"],
                         "minute": round((c["t"] - inc["alert"]) / 60, 1)} for c in inc["changes"]],
            "ticks": ticks, "card": grade(inc, ticks)}


def summarize(cards: list[dict]) -> dict:
    ok = [c for c in cards if c["correct"]]
    times = [c["minutes_to_correct"] for c in ok if c["minutes_to_correct"] is not None]
    rec = [c["recall"] for c in cards if c["recall"] is not None]
    prec = [c["precision"] for c in cards if c["precision"] is not None]
    return {"n": len(cards), "correct": round(len(ok) / len(cards), 3),
            "median_minutes": median(times) if times else None,
            "recall": round(sum(rec) / len(rec), 3) if rec else None,
            "precision": round(sum(prec) / len(prec), 3) if prec else None,
            "false_causes": sum(bool(c["false_cause_at"]) for c in cards)}
