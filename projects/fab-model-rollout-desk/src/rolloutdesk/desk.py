"""Puts checks, work and plan together for one visitor's settings. Keeps no state."""
import inspect
from functools import lru_cache

import numpy as np

from . import data, notebook, plan, rules, words
from .store import SQL, store

FAB = {f.id: f for f in data.FABS}
SENSOR_OF = {"clamp leak": 2, "gas leak": 0, "match drift": 1, "arc": 1}


@lru_cache(maxsize=4096)
def replay(fab: str, kinds: tuple[str, ...], most: float) -> tuple[str, tuple]:
    """Scores the recorded wafers again with this work done, and judges the result."""
    wafers, limit = store().wafers(fab, kinds)
    version = words.LATEST if "upgrade" in kinds else FAB[fab].version
    found = rules.checks(wafers, limit, most, "keep" in kinds, version)
    return rules.decide(found), tuple(found)


def kinds_for(fab: str) -> list[str]:
    """Work that can change something here."""
    same = replay(fab, (), 100.0)[1][0]["ok"]
    old = not rules.at_least(FAB[fab].version, rules.NEEDS_VERSION)
    return ([] if same else ["window"]) + ["own", "raise", "keep"] + (["upgrade"] if old else [])


def all_items() -> set[str]:
    return {plan.item(k, f.id) for f in data.FABS for k in kinds_for(f.id)}


def kinds_at(fab: str, work) -> tuple[str, ...]:
    """The part of a work list that touches this fab."""
    return tuple(k for k in kinds_for(fab) if plan.item(k, fab) in work)


def menu(s) -> dict:
    return {f.id: plan.options(f.id, kinds_for(f.id), lambda fab, k: replay(fab, k, s.most(fab))[0], s.prices())
            for f in data.FABS}


def verdict(fab: str, work, most: float) -> dict:
    decision, found = replay(fab, kinds_at(fab, work), most)
    return {"decision": decision, "label": words.DECISION[decision], "means": words.MEANS[decision],
            "checks": words.dress(found), "blockers": words.blockers(found)}


def left_out(s, chosen: dict, choices: dict) -> list[dict]:
    """Why a fab is not switched on in the recommended plan."""
    out = []
    free = (s.eng - chosen["eng"], s.ds - chosen["ds"])
    for f in data.FABS:
        if f.id in chosen["on"]:
            continue
        opens = [o for o in choices[f.id] if o["decision"] == rules.ON]
        if opens:
            extra = []
            for o in opens:
                whole = set(chosen["work"]) | {plan.item(k, f.id) for k in o["work"]}
                eng, ds = plan.price(whole, s.prices())
                extra.append((eng - chosen["eng"], ds - chosen["ds"]))
            need = min(extra, key=sum)
            why = (f"Alarms on would take {words.days(*need)} more. "
                   f"This plan leaves {words.days(*free)}.")
        else:
            rank = [rules.HOLD, rules.SILENT, rules.ON]
            top = max(choices[f.id], key=lambda o: rank.index(o["decision"]))
            found = replay(f.id, top["work"], s.most(f.id))[1]
            why = "No work on this list gets alarms on here. " + " ".join(words.blockers(found))
        out.append({"fab": f.id, "name": f.name, "promised": f.id in s.promised, "why": why,
                    "possible": bool(opens)})
    return out


def board(s) -> dict:
    prices = s.prices()
    choices = menu(s)
    chosen = plan.best(choices, prices, s.eng, s.ds, set(s.promised))
    more = plan.one_more(choices, prices, s.eng, s.ds, set(s.promised))
    used = plan.price(s.work, prices)
    fabs = []
    for f in data.FABS:
        fabs.append({"id": f.id, "name": f.name, "hz": f.hz, "version": f.version, "lab": f.id == data.LAB,
                     "promised": f.id in s.promised, "max": s.most(f.id),
                     "now": verdict(f.id, (), s.most(f.id)), "after": verdict(f.id, s.work, s.most(f.id))})
    order = sorted(all_items(), key=lambda w: (w != plan.SHARED, w.split(":")[-1], list(plan.COSTS).index(
        w.split(":")[0])))
    items = [{"id": w, "label": words.work(*w.split(":")), "eng": prices[w.split(":")[0]][0],
              "ds": prices[w.split(":")[0]][1], "ticked": w in s.work,
              "fab": w.partition(":")[2] or None, "planned": w in chosen["work"]} for w in order]
    lab = {c["id"]: c for c in replay(data.LAB, (), s.most(data.LAB))[1]}
    return {
        "fabs": fabs, "items": items, "used": {"eng": used[0], "ds": used[1]},
        "over": used[0] > s.eng or used[1] > s.ds,
        "plan": {**chosen, "labels": [words.work(*w.split(":")) for w in chosen["work"]],
                 "left_out": left_out(s, chosen, choices)},
        "one_more": None if more is None else {
            "days": words.days(more["eng"], more["ds"]), "names": [words.NAME[f] for f in more["fabs"]]},
        "claim": {"fab": words.NAME[data.LAB], "caught": lab["proof"]["caught"], "bad": lab["proof"]["n"],
                  "false": lab["false"]["count"], "good": lab["false"]["n"]},
        "counted": {"judged": data.JUDGED_LOTS, "setup": data.SETUP_LOTS, "in_lot": data.WAFERS_IN_LOT},
    }


def example(fab: str, wafers, limit: float, keep: bool) -> int:
    """The judged wafer that shows this fab's problem best."""
    judged = [i for i, w in enumerate(wafers) if not w.setup]
    tests = (
        lambda w: w.bad and w.notebook > limit >= w.product,
        lambda w: not w.bad and w.product > limit >= w.notebook,
        lambda w: w.bad and w.today and not rules.alarm(w, limit, keep),
        lambda w: not w.bad and rules.alarm(w, limit, keep),
        lambda w: w.bad,
    )
    for test in tests:
        hits = [i for i in judged if test(wafers[i])]
        if hits:
            return max(hits, key=lambda i: (round(abs(wafers[i].product - wafers[i].notebook), 6), wafers[i].notebook))
    return judged[0]


def detail(fab: str, s) -> dict:
    f = FAB[fab]
    kinds = kinds_at(fab, s.work)
    wafers, limit = store().wafers(fab, kinds)
    meta = store().meta[fab]
    i = example(fab, wafers, limit, "keep" in kinds)
    w, m = wafers[i], meta[i]
    raw = store().trace(m[0])
    used = "fixed" if plan.SHARED in s.work else "shipped"
    taken, *means = raw["cuts"][used]
    right, *right_means = raw["cuts"]["fixed"]
    start = next(r[1] for r in raw["rows"] if r[2] == "main etch")
    if m[6]:
        sensor = SENSOR_OF[m[6]]
    else:  # a good wafer: the sensor that pushes the score up
        usual = store().models[fab if "own" in kinds else "common"]["mean"][::2]
        sensor = int(np.argmax(np.abs(np.array(means) - usual) / data.WAFER_TO_WAFER))
    end = raw["rows"][-1][1] + 1 / f.hz

    rows, seen = [], set()
    offered = kinds_for(fab)
    opens = sorted((o for o in menu(s)[fab] if o["decision"] == rules.ON),
                   key=lambda o: sum(plan.price(o["work"], s.prices())))
    for work in [(), *((k,) for k in offered), *([opens[0]["work"]] if opens else []), kinds]:
        if work in seen:
            continue
        seen.add(work)
        decision, found = replay(fab, work, s.most(fab))
        by = {c["id"]: words.short(c) for c in found}
        eng, ds = plan.price(work, s.prices())
        rows.append({"work": [plan.item(k, fab) for k in work],
                     "label": " + ".join(words.work(k, fab) for k in work) or "Nothing, as it is today",
                     "eng": eng, "ds": ds, "decision": decision, "means": words.DECISION[decision], "cells": by,
                     "ticked": work == kinds})
    return {
        "id": fab, "name": f.name, "hz": f.hz, "limit": round(limit, 1), **verdict(fab, s.work, s.most(fab)),
        "options": rows,
        "wafer": {"label": m[3], "bad": w.bad, "fault": m[6] or None, "notebook": round(w.notebook, 1),
                  "product": round(w.product, 1), "today": w.today, "kept": "keep" in kinds,
                  "sensor": sensor, "differ": abs(w.product - w.notebook) > limit / 1000,
                  "t": [r[1] for r in raw["rows"]],
                  "values": [[r[k] for r in raw["rows"]] for k in (3, 4, 5)],
                  "notebook_window": [start, 35], "product_window": [start, min(end, start + taken / f.hz)],
                  "readings": {"notebook": right, "product": taken},
                  "means": {"notebook": right_means, "product": means}},
        "scores": [{"wafer": x[3], "bad": bool(x[5]), "score": round(max(y.product, 0.1), 2),
                    "alarm": rules.alarm(y, limit, "keep" in kinds)}
                   for x, y in zip(meta, wafers, strict=True) if not y.setup],
        "code": {"notebook": next(line.strip() for line in inspect.getsource(notebook.features).splitlines()
                                  if "main etch" in line),
                 "product": SQL["window_fixed" if used == "fixed" else "window_as_shipped"]},
    }


def sample_csv(fab: str = "corran") -> dict:
    wafers, limit = store().wafers(fab, ())
    lines = ["lot,wafer,set_up,bad,notebook_score,product_score,today_alarm"]
    yes = np.array(["no", "yes"])
    lines += [f"{w.lot},{m[3]},{yes[int(w.setup)]},{yes[int(w.bad)]},{w.notebook:.3f},{w.product:.3f},"
              f"{yes[int(w.today)]}" for m, w in zip(store().meta[fab], wafers, strict=True)]
    return {"csv": "\n".join(lines), "limit": round(limit, 1), "name": words.NAME[fab]}
