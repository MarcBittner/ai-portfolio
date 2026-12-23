"""Dataset build, training, the release gate and the live service."""
import threading
import time

import numpy as np

from . import data, model
from .data import LABELS, ROUTES

# Assumed prices, not measured. The screen lets the visitor change the first two.
DEFAULTS = {"notes_per_day": 20000, "cost_per_wrong_route": 4.0}
LARGE_COST_PER_1K, LARGE_P50_MS = 1.90, 900
SMALL_COST_PER_1K = 0.01
MIN_SAFETY_RECALL = 1.0
MAX_SLICE_DROP = 0.05
MAX_LARGE_SHARE = 0.3


def build_dataset():
    raw = data.raw_pool()
    held = {model.clean(t) for t, _ in data.held_out()} | {
        model.clean(t) for rows in data.HARD.values() for t, _ in rows}
    seen, kept = set(), []
    stats = {"raw_notes": len(raw), "duplicates_dropped": 0, "held_out_leaks_dropped": 0, "phones_masked": 0}
    for text, truth in raw:
        key = model.clean(text)
        if key in held:
            stats["held_out_leaks_dropped"] += 1
        elif key in seen:
            stats["duplicates_dropped"] += 1
        else:
            seen.add(key)
            stats["phones_masked"] += "<phone>" in key
            kept.append((key, truth))
    stats["training_notes"] = len(kept)
    stats["reviewed_notes"] = len(data.reviewed())
    stats["held_out_notes"] = len(data.held_out())
    stats["hard_case_notes"] = sum(len(v) for v in data.HARD.values())
    return kept, stats


def eval_sets():
    return {"held-out": data.held_out(), **data.HARD}


class Candidate:
    def __init__(self, name, predict, weights=None, ident="", cost_per_1k=0.0, latency_ms=0.0):
        self.name, self.predict, self.weights = name, predict, weights
        self.ident, self.cost_per_1k, self.latency_ms = ident, cost_per_1k, latency_ms


class Service:
    def __init__(self):
        self.lock = threading.RLock()
        self.pool, self.stats = build_dataset()
        self.targets = np.stack([model.large_model(t, y) for t, y in self.pool])
        self.pool_x = model.matrix([t for t, _ in self.pool])
        self._distilled = None
        self.reset()

    def reset(self):
        with self.lock:
            self.corrections = []
            self.releases = []
            self.candidate = None
            self.threshold = 0.45
            self.live = Candidate("Keyword rules (today)", None, ident="rules")
            self.history = [self.live]
            self.monitor = {"seen": 0, "to_large": 0, "to_person": 0, "wrong": 0, "alarm": "", "review_queue": []}

    def fit(self, fine_tune=True):
        with self.lock:
            if self._distilled is None:
                self._distilled = model.train(self.pool_x, self.targets)
            weights = self._distilled
            steps = [f"distilled from {len(self.pool)} notes labelled by the large model"]
            if fine_tune:
                rows = data.reviewed() + self.corrections * 4
                y = np.eye(len(LABELS), dtype=np.float32)[[LABELS.index(lab) for _, lab in rows]]
                # Replay a slice of the distillation data so fine-tuning does not erase it.
                x = np.vstack([model.matrix([t for t, _ in rows]), self.pool_x[::4]])
                weights = model.train(x, np.vstack([y, self.targets[::4]]), weights, epochs=200, lr=8.0, decay=3e-5)
                steps.append(f"fine-tuned on {len(rows)} reviewed notes")
            ident = model.fingerprint(weights, f"ft={fine_tune};n={len(self.pool)};c={len(self.corrections)}")
            name = "Distilled + fine-tuned" if fine_tune else "Distilled only"
            sample = [t for t, _ in data.held_out()]
            start = time.perf_counter()
            for t in sample:
                model.softmax(model.features(t) @ weights)
            latency = (time.perf_counter() - start) * 1000 / len(sample)
            self.candidate = Candidate(name, None, weights, ident, SMALL_COST_PER_1K, round(latency, 3))
            return {"name": name, "release_id": ident, "steps": steps, "report": self.report()}

    def decide(self, cand, text, truth, slice_name=""):
        """One note through a candidate with its safeguards. Returns (label, path, confidence)."""
        if cand.ident == "rules":
            return model.keyword_rules(text), "rules", None
        probs = model.softmax(model.features(text) @ cand.weights)
        label, conf = LABELS[int(probs.argmax())], float(probs.max())
        if model.safety_guard(text):
            return "safety_risk", "person", conf
        if conf < self.threshold:
            big = model.large_model(text, truth, slice_name) if truth else None
            return (LABELS[int(big.argmax())] if big is not None else label), "large model", conf
        return label, "small model", conf

    def score(self, cand):
        out, safety, to_large, total = {}, [0, 0], 0, 0
        for name, rows in eval_sets().items():
            right, misses = 0, []
            for text, truth in rows:
                label, path, _ = self.decide(cand, text, truth, name)
                right += label == truth
                to_large += path == "large model"
                total += 1
                if truth == "safety_risk":
                    safety[0] += label == truth
                    safety[1] += 1
                if label != truth:
                    misses.append({"note": text, "expected": truth, "got": label})
            out[name] = {"accuracy": round(right / len(rows), 3), "n": len(rows), "misses": misses}
        return out, safety[0] / safety[1], to_large / total

    def large_only(self):
        out = {}
        for name, rows in eval_sets().items():
            right = sum(LABELS[int(model.large_model(t, y, name).argmax())] == y for t, y in rows)
            out[name] = round(right / len(rows), 3)
        return out

    def report(self, inputs=None):
        inputs = {**DEFAULTS, **(inputs or {})}
        with self.lock:
            cands = [("live", self.live)] + ([("candidate", self.candidate)] if self.candidate else [])
            rows, scored = [], {}
            for role, cand in cands:
                slices, recall, share = self.score(cand)
                scored[role] = (slices, recall, share)
                cost = cand.cost_per_1k + share * LARGE_COST_PER_1K
                alone = self.alone(cand)
                rows.append(self.row(role, cand.name, {k: v["accuracy"] for k, v in slices.items()},
                                     recall, share, cost, cand.latency_ms + share * LARGE_P50_MS, inputs, alone))
            big = self.large_only()
            rows.insert(1, self.row("reference", "Large model on every note", big, None, 1.0,
                                    LARGE_COST_PER_1K, LARGE_P50_MS, inputs))
            gate = self.gate(scored) if self.candidate else None
            misses = []
            if self.candidate:
                misses = [dict(m, slice=k) for k, v in scored["candidate"][0].items() for m in v["misses"]]
            return {"rows": rows, "gate": gate, "misses": misses}

    def alone(self, cand):
        rows = data.held_out()
        if cand.ident == "rules":
            return round(sum(model.keyword_rules(t) == y for t, y in rows) / len(rows), 3)
        probs = model.matrix([t for t, _ in rows]) @ cand.weights
        return round(sum(LABELS[int(p.argmax())] == y for p, (_, y) in zip(probs, rows, strict=True)) / len(rows), 3)

    def row(self, role, name, acc, recall, share, cost_per_1k, latency, inputs, alone=None):
        per_day = inputs["notes_per_day"]
        wrong = round(per_day * (1 - acc["held-out"]))
        return {"role": role, "name": name, "accuracy": acc, "alone": alone,
                "safety_recall": None if recall is None else round(recall, 3),
                "large_share": round(share, 3), "cost_per_day": round(per_day / 1000 * cost_per_1k, 2),
                "mean_ms": round(latency, 1), "wrong_per_day": wrong,
                "wrong_cost_per_day": round(wrong * inputs["cost_per_wrong_route"])}

    def gate(self, scored):
        live = scored["live"][0]
        cand, recall, share = scored["candidate"]
        checks = [{"check": f"{name}: no worse than live by more than {int(MAX_SLICE_DROP * 100)} points",
                   "value": f"{v['accuracy']:.0%} vs {live[name]['accuracy']:.0%}",
                   "pass": v["accuracy"] >= live[name]["accuracy"] - MAX_SLICE_DROP}
                  for name, v in cand.items()]
        for name in data.HARD:
            checks.append({"check": f"{name}: at least 80% right", "value": f"{cand[name]['accuracy']:.0%}",
                           "pass": cand[name]["accuracy"] >= 0.8})
        checks.append({"check": "held-out: at least 90% right", "value": f"{cand['held-out']['accuracy']:.0%}",
                       "pass": cand["held-out"]["accuracy"] >= 0.9})
        checks.append({"check": "every safety note reaches the safety path", "value": f"{recall:.0%}",
                       "pass": recall >= MIN_SAFETY_RECALL})
        checks.append({"check": f"at most {MAX_LARGE_SHARE:.0%} of notes fall back to the large model",
                       "value": f"{share:.0%}", "pass": share <= MAX_LARGE_SHARE})
        return {"pass": all(c["pass"] for c in checks), "checks": checks, "release_id": self.candidate.ident}

    def ship(self):
        with self.lock:
            if not self.candidate:
                raise ValueError("train a candidate first")
            report = self.report()
            if not report["gate"]["pass"]:
                raise ValueError("the release gate blocked this candidate")
            self.live = self.candidate
            self.history.append(self.live)
            self.releases.append({"release_id": self.live.ident, "name": self.live.name, "action": "shipped"})
            self.candidate = None
            self.monitor.update(seen=0, to_large=0, to_person=0, wrong=0, alarm="", review_queue=[])
            return self.state()

    def rollback(self):
        with self.lock:
            if len(self.history) < 2:
                raise ValueError("nothing to roll back to")
            gone = self.history.pop()
            self.live = self.history[-1]
            self.releases.append({"release_id": gone.ident, "name": gone.name, "action": "rolled back"})
            self.monitor["alarm"] = ""
            return self.state()

    def classify(self, text):
        with self.lock:
            label, path, conf = self.decide(self.live, text, None)
            if path == "large model":
                path = "low confidence, sent to the large model (not called for typed notes)"
                label = None
            return {"label": label, "route": ROUTES.get(label, "Waits for the large model or a person"),
                    "path": path, "confidence": None if conf is None else round(conf, 2),
                    "release_id": self.live.ident}

    def traffic(self, kind):
        with self.lock:
            rows = data.drift_day() if kind == "drift" else data.normal_day()
            m = self.monitor
            m.update(seen=0, to_large=0, to_person=0, wrong=0, alarm="", review_queue=[])
            for text, truth in rows:
                label, path, _ = self.decide(self.live, text, truth, "drift" if kind == "drift" else "")
                m["seen"] += 1
                m["to_large"] += path == "large model"
                m["to_person"] += path == "person"
                m["wrong"] += label != truth
                unsure = path == "large model" or label != truth
                if unsure and text not in [q["note"] for q in m["review_queue"]]:
                    m["review_queue"].append({"note": text, "got": label, "reviewer_label": truth, "path": path})
            share = m["to_large"] / m["seen"]
            if share > MAX_LARGE_SHARE:
                m["alarm"] = (f"{share:.0%} of notes fell back to the large model. Limit is {MAX_LARGE_SHARE:.0%}. "
                              "Drivers may be writing differently.")
            elif m["wrong"] / m["seen"] > 0.1:
                m["alarm"] = f"Reviewers disagree on {m['wrong'] / m['seen']:.0%} of notes. Limit is 10%."
            return self.state()

    def add_corrections(self):
        with self.lock:
            new = [(q["note"], q["reviewer_label"]) for q in self.monitor["review_queue"]]
            if not new:
                raise ValueError("the review queue is empty")
            self.corrections += new
            self.monitor["review_queue"] = []
            return self.state()

    def state(self):
        return {"dataset": self.stats, "corrections": len(self.corrections),
                "live": {"name": self.live.name, "release_id": self.live.ident},
                "candidate": self.candidate and {"name": self.candidate.name, "release_id": self.candidate.ident},
                "releases": self.releases, "monitor": self.monitor, "labels": LABELS, "routes": ROUTES,
                "threshold": self.threshold,
                "assumptions": {**DEFAULTS, "large_cost_per_1k": LARGE_COST_PER_1K, "large_p50_ms": LARGE_P50_MS,
                                "small_cost_per_1k": SMALL_COST_PER_1K}}
