"""The prototype for the top candidate: a message router trained on the client's labelled export,
a validator that gates it on a held-out sample, and a diagnosis when the gate fails."""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from statistics import median
from typing import Any

from .data import CLASSES, ROUTES, samples
from .score import rank

TOKEN = re.compile(r"[a-z]+")
MIN_COVERAGE = 0.5
GATE = {"precision": 0.95, "automation": 0.65, "channel": 0.40, "unsafe": 0.10}
GRID = [0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.6, 0.8, 1.2]


def tokens(text: str) -> list[str]:
    w = TOKEN.findall(text.lower())
    return w + [f"{a}_{b}" for a, b in zip(w, w[1:], strict=False)]


class Router:
    def __init__(self, classes: list[str], human_only: set[str] | None = None):
        self.classes = classes
        self.human_only = human_only or set()
        self.counts: dict[str, Counter] = {c: Counter() for c in classes}
        self.docs: Counter = Counter()
        self.vocab: set[str] = set()
        self.threshold = 0.2

    def fit(self, rows: list[dict[str, str]]) -> Router:
        for r in rows:
            t = tokens(r["text"])
            self.counts[r["label"]].update(t)
            self.docs[r["label"]] += 1
            self.vocab.update(t)
        self.total = {c: sum(self.counts[c].values()) for c in self.classes}
        return self

    def scores(self, text: str) -> tuple[dict[str, float], int, int]:
        t = tokens(text)
        known = [x for x in t if x in self.vocab]
        n = sum(self.docs.values())
        v = len(self.vocab) + 1
        ll = {}
        for c in self.classes:
            s = math.log((self.docs[c] + 1) / (n + len(self.classes)))
            for x in known:
                s += math.log((self.counts[c][x] + 1) / (self.total[c] + v))
            ll[c] = s
        return ll, len(known), len(t)

    def predict(self, text: str) -> dict[str, Any]:
        ll, known, n = self.scores(text)
        order = sorted(ll, key=lambda c: -ll[c])
        margin = (ll[order[0]] - ll[order[1]]) / max(known, 1)
        coverage = known / max(n, 1)
        near_human = order[0] not in self.human_only and order[1] in self.human_only and margin < self.threshold * 4
        return {"label": order[0], "runner_up": order[1], "margin": round(margin, 3), "coverage": round(coverage, 2),
                "abstain": coverage < MIN_COVERAGE or margin < self.threshold or near_human}


def _tune(classes: dict[str, bool], rows: list[dict[str, str]]) -> float:
    dev = [r for i, r in enumerate(rows) if i % 4 == 0]
    tr = [r for i, r in enumerate(rows) if i % 4]
    m = Router(list(classes), {c for c, a in classes.items() if not a}).fit(tr)
    for t in GRID:
        m.threshold = t
        auto = [(r, m.predict(r["text"])) for r in dev]
        auto = [(r, p) for r, p in auto if not p["abstain"] and classes[p["label"]]]
        if auto and sum(p["label"] == r["label"] for r, p in auto) / len(auto) >= 0.97:
            return t
    return GRID[-1]


def train(cid: str, with_fix: bool = False, drop_source: str | None = None) -> Router:
    rows = [r for r in samples(cid, "train") if r["source"] != drop_source] + (samples(cid, "fixbatch") if with_fix else [])
    classes = CLASSES[cid]
    m = Router(list(classes), {c for c, a in classes.items() if not a})
    m.threshold = _tune(classes, rows)
    m.fit(rows)
    return m


def wilson_lower(k: int, n: int, z: float = 1.96) -> float:
    if n == 0:
        return 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - a) / d


def validate(cid: str, model: Router, rows: list[dict[str, str]] | None = None) -> dict[str, Any]:
    rows = rows if rows is not None else samples(cid, "holdout")
    classes = CLASSES[cid]
    per_src: dict[str, dict[str, Any]] = defaultdict(lambda: {"n": 0, "auto": 0, "right": 0, "cov": 0.0})
    per_cls: dict[str, dict[str, int]] = {c: {"n": 0, "auto": 0, "right": 0, "human": 0} for c in classes}
    confusions: Counter = Counter()
    abstained: list[dict[str, Any]] = []
    auto = right = unsafe = human_only = 0
    for r in rows:
        p = model.predict(r["text"])
        s = per_src[r["source"]]
        s["n"] += 1
        s["cov"] += p["coverage"]
        per_cls[r["label"]]["n"] += 1
        is_auto = not p["abstain"] and classes[p["label"]]
        if not classes[r["label"]]:
            human_only += 1
        if is_auto:
            auto += 1
            s["auto"] += 1
            per_cls[r["label"]]["auto"] += 1
            if p["label"] == r["label"]:
                right += 1
                s["right"] += 1
                per_cls[r["label"]]["right"] += 1
            else:
                confusions[(r["label"], p["label"])] += 1
                if not classes[r["label"]]:
                    unsafe += 1
        else:
            per_cls[r["label"]]["human"] += 1
            if p["abstain"]:
                abstained.append({**r, "pred": p})
    n = len(rows)
    metrics = {
        "n": n, "auto": auto, "automation": round(auto / n, 3), "precision": round(right / auto, 3) if auto else 0.0,
        "precision_lower95": round(wilson_lower(right, auto), 3), "unsafe": round(unsafe / human_only, 3) if human_only else 0.0,
        "unsafe_n": unsafe, "human_only_n": human_only,
    }
    sources = {k: {"n": v["n"], "automation": round(v["auto"] / v["n"], 3), "precision": round(v["right"] / v["auto"], 3) if v["auto"] else None,
                   "unseen_tokens": round(1 - v["cov"] / v["n"], 2)} for k, v in per_src.items()}
    checks = [
        {"check": "precision of automated routes", "value": metrics["precision"], "gate": f">= {GATE['precision']}", "ok": metrics["precision"] >= GATE["precision"]},
        {"check": "share of messages routed without a person", "value": metrics["automation"], "gate": f">= {GATE['automation']}", "ok": metrics["automation"] >= GATE["automation"]},
        {"check": "worst channel's share routed without a person", "value": min(x["automation"] for x in sources.values()),
         "gate": f">= {GATE['channel']}", "ok": min(x["automation"] for x in sources.values()) >= GATE["channel"]},
        {"check": "human-only messages auto-routed (unsafe)", "value": metrics["unsafe"], "gate": f"<= {GATE['unsafe']}", "ok": metrics["unsafe"] <= GATE["unsafe"]},
    ]
    classes_out = {c: {"n": v["n"], "automated": v["auto"], "correct": v["right"], "to_person": v["human"],
                       "precision": round(v["right"] / v["auto"], 3) if v["auto"] else None} for c, v in per_cls.items()}
    return {"metrics": metrics, "checks": checks, "ready": all(c["ok"] for c in checks), "sources": sources, "classes": classes_out,
            "confusions": [{"truth": a, "read_as": b, "n": k} for (a, b), k in confusions.most_common(3)], "_abstained": abstained,
            "threshold": model.threshold}


def diagnose(cid: str, model: Router, v: dict[str, Any], rows: list[dict[str, str]] | None = None) -> dict[str, Any]:
    rows = rows if rows is not None else samples(cid, "holdout")
    src = v["sources"]
    for name, s in src.items():
        others = [o["automation"] for k, o in src.items() if k != name and o["n"] >= 10]
        if s["n"] >= 10 and others and s["automation"] < 0.5 * median(others):
            unseen = Counter()
            ex = []
            for r in rows:
                if r["source"] == name:
                    ex.append(r["text"]) if len(ex) < 2 else None
                    unseen.update(t for t in set(tokens(r["text"])) if t not in model.vocab and "_" not in t and len(t) > 1)
            fix = samples(cid, "fixbatch")
            return {"cause": "input_drift", "source": name,
                    "text": f"Messages from {name} are handled automatically {s['automation']:.0%} of the time against a median of "
                            f"{median(others):.0%} for the other channels, and {s['unseen_tokens']:.0%} of their words never appear in the training export. "
                            f"The channel changed after the export was taken.",
                    "evidence": {"unseen_words": [w for w, _ in unseen.most_common(6)], "examples": ex},
                    "fix": f"Label {len(fix)} recent {name} messages and retrain; do not lower the confidence threshold, that would hide the problem."
                           if fix else f"Ask the client for labelled {name} messages and retrain."}
    if v["confusions"]:
        c = v["confusions"][0]
        return {"cause": "class_confusion", "source": None,
                "text": f"{c['n']} {c['truth']} messages were routed as {c['read_as']}.",
                "evidence": {"unseen_words": [], "examples": []},
                "fix": "Add labelled examples that separate the two classes or send both to a person."}
    return {"cause": "none", "source": None, "text": "No gate failed.", "evidence": {"unseen_words": [], "examples": []}, "fix": ""}


def impact(cid: str, m: dict[str, Any]) -> dict[str, Any]:
    top = rank(cid)["ranked"][0]
    vol = top["facts"]["per_week"]["value"]
    mins = top["facts"]["minutes"]["value"]
    before = vol * mins / 60
    a, p = m["automation"], m["precision"]
    lower = m["precision_lower95"]

    def after(prec: float) -> float:
        return round(before * (1 - a) + a * vol * 0.1 * 0.5 * mins / 60 + (1 - prec) * a * vol * 3 * mins / 60, 1)

    return {"process": top["name"], "per_week": vol, "minutes": mins, "hours_before": round(before, 1), "hours_after": after(p),
            "hours_saved": round(before - after(p), 1), "hours_saved_conservative": round(before - after(lower), 1),
            "formula": "after = manual hours x (1 - automated share) + spot-check 10% of automated at half the handling time + "
                       "wrong routes x 3x handling time. Precision for the conservative figure is the lower 95% Wilson bound."}


def spec(cid: str, model: Router) -> dict[str, Any]:
    top = {}
    for c in model.classes:
        tot = model.total[c]
        sc = sorted(((model.counts[c][t] / tot) / (sum(model.counts[o][t] for o in model.classes if o != c) / sum(model.total[o] for o in model.classes if o != c) + 1e-6), t)
                    for t in model.counts[c] if "_" not in t and model.counts[c][t] >= 5)
        top[c] = [t for _, t in sc[-4:][::-1]]
    return {"process": rank(cid)["ranked"][0]["name"], "classes": list(model.classes), "automated_classes": [c for c, a in CLASSES[cid].items() if a],
            "human_only_classes": [c for c, a in CLASSES[cid].items() if not a], "routes": ROUTES[cid], "confidence_threshold": model.threshold,
            "min_word_coverage": MIN_COVERAGE, "trained_on": sum(model.docs.values()), "signature_words": top}


def playbook(cid: str, v: dict[str, Any], imp: dict[str, Any], spec_: dict[str, Any]) -> str:
    m = v["metrics"]
    return (f"# Playbook: routing {imp['process'].lower()}\n"
            f"1. Export labelled history from every channel, newest first. Trained on {spec_['trained_on']} messages.\n"
            f"2. Route automatically only where the classifier is confident. Threshold {spec_['confidence_threshold']}, "
            f"human-only classes: {', '.join(spec_['human_only_classes'])}.\n"
            f"3. Gate before go-live on a held-out sample: precision >= {GATE['precision']}, automated share >= {GATE['automation']}. "
            f"Measured {m['precision']} and {m['automation']}.\n"
            f"4. Expected saving {imp['hours_saved']} hours a week ({imp['hours_saved_conservative']} at the conservative bound).\n"
            f"5. Re-run the gate on the newest messages every month; a new channel or template shows up as a drop in automated share.\n")
