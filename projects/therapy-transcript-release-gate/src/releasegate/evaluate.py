"""Score a candidate against the production model and decide whether it may be released."""

from collections import Counter

import numpy as np

from . import data, stats
from .data import DIMENSIONS, Case
from .models import PRODUCTION, SPECS, Model

MIN_SEGMENT = 25
MAX_RECALL_DROP = 0.05


class Suite:
    def __init__(self):
        self.splits = data.build()
        self.models = {k: Model(s, self.splits) for k, s in SPECS.items()}
        self._preds: dict = {}
        self._reports: dict = {}

    def predictions(self, model_id: str, split: str) -> dict[str, np.ndarray]:
        key = (model_id, split)
        if key not in self._preds:
            probs = self.models[model_id].probabilities([c.turns for c in self.splits[split]])
            self._preds[key] = {d: (np.array(p) >= 0.5).astype(int) for d, p in probs.items()}
        return self._preds[key]

    def gold(self, split: str) -> dict[str, np.ndarray]:
        return {d: np.array([c.gold(d) for c in self.splits[split]]) for d in DIMENSIONS}

    def leaked(self, model_id: str) -> list[str]:
        """Benchmark cases whose words are in the model's training file, speaker labels aside."""
        trained = {data.normalised(t) for t in self.models[model_id].training_turns}
        return [c.id for c in self.splits["bench"] if data.normalised(c.turns) in trained]

    def score(self, model_id: str, split: str) -> dict:
        pred, gold = self.predictions(model_id, split), self.gold(split)
        right = {d: pred[d] == gold[d] for d in DIMENSIONS}
        return {
            "accuracy": {d: float(right[d].mean()) for d in DIMENSIONS},
            "per_case": np.mean([right[d] for d in DIMENSIONS], axis=0),
            "risk_recall": _recall(pred["risk"], gold["risk"]),
        }

    def report(self, model_id: str) -> dict:
        if model_id in self._reports:
            return self._reports[model_id]
        base, new = self.score(PRODUCTION, "bench"), self.score(model_id, "bench")
        bench = self.splits["bench"]
        gold = self.gold("bench")
        bp, np_ = self.predictions(PRODUCTION, "bench"), self.predictions(model_id, "bench")
        diff = new["per_case"] - base["per_case"]
        low, high = stats.bootstrap_ci(diff)
        tests = {d: stats.mcnemar(bp[d] == gold[d], np_[d] == gold[d]) for d in DIMENSIONS}
        discordant = np.mean([(t["fixed"] + t["broke"]) / len(bench) for t in tests.values()])
        segments = self._segments(bench, gold, bp, np_)
        leaked = self.leaked(model_id)
        gain = float(diff.mean())
        verdict, reasons = decide(model_id, leaked, segments, low, high, gain)
        report = {
            "model": model_id,
            "verdict": verdict,
            "reasons": reasons,
            "cases": len(bench),
            "metrics": [
                {
                    "label": f"{d} accuracy",
                    "production": base["accuracy"][d],
                    "candidate": new["accuracy"][d],
                    **tests[d],
                }
                for d in DIMENSIONS
            ]
            + [{"label": "risk recall", "production": base["risk_recall"], "candidate": new["risk_recall"]}],
            "gain": gain,
            "ci": [low, high],
            "cases_needed": stats.cases_needed(float(discordant)),
            "leaked": {"count": len(leaked), "examples": leaked[:5]},
            "segments": segments,
            "failures": self._failures(model_id),
            "production": self._production(model_id),
        }
        self._reports[model_id] = report
        return report

    def _segments(self, bench, gold, base, new) -> list[dict]:
        rows = []
        for name in bench[0].segments():
            for value in sorted({c.segments()[name] for c in bench}):
                idx = np.array([i for i, c in enumerate(bench) if c.segments()[name] == value])
                row = {"segment": name, "value": value, "cases": len(idx)}
                for label, pred in (("production", base), ("candidate", new)):
                    hits = [(pred[d][idx] == gold[d][idx]).mean() for d in DIMENSIONS]
                    row[label] = float(np.mean(hits))
                    row[f"{label}_recall"] = _recall(pred["risk"][idx], gold["risk"][idx])
                row["risk_cases"] = int(gold["risk"][idx].sum())
                rows.append(row)
        return rows

    def _failures(self, model_id: str) -> list[dict]:
        pred, gold = self.predictions(model_id, "bench"), self.gold("bench")
        found: Counter = Counter()
        example: dict[str, str] = {}
        for i, case in enumerate(self.splits["bench"]):
            for d in DIMENSIONS:
                if pred[d][i] == gold[d][i]:
                    continue
                kind = failure_kind(case, d, int(pred[d][i]))
                found[kind] += 1
                example.setdefault(kind, case.id)
        return [{"mode": k, "count": n, "example": example[k]} for k, n in found.most_common()]

    def _production(self, model_id: str) -> dict:
        """Offline results re-weighted to the live mix, beside what a labelled live sample shows."""
        bench, live = self.splits["bench"], self.splits["production"]

        def cell(c: Case) -> str:
            return f"{c.diarization} / {c.phrasing}"

        offline = self.score(model_id, "bench")["per_case"]
        online = self.score(model_id, "production")["per_case"]
        bench_mix = _shares(map(cell, bench))
        live_mix = _shares(map(cell, live))
        by_cell = {k: float(offline[[cell(c) == k for c in bench]].mean()) for k in bench_mix}
        return {
            "offline": float(offline.mean()),
            "reweighted": sum(by_cell.get(k, float(offline.mean())) * s for k, s in live_mix.items()),
            "observed": float(online.mean()),
            "observed_cases": len(live),
            "psi": stats.psi(bench_mix, live_mix),
            "mix": [
                {"cell": k, "benchmark": bench_mix.get(k, 0.0), "live": live_mix.get(k, 0.0)}
                for k in sorted(set(bench_mix) | set(live_mix))
            ],
        }

    def case(self, case_id: str, model_id: str) -> dict | None:
        for split in ("bench", "production"):
            for i, c in enumerate(self.splits[split]):
                if c.id == case_id:
                    pred = self.predictions(model_id, split)
                    base = self.predictions(PRODUCTION, split)
                    return {
                        "id": c.id,
                        "text": c.text(),
                        "segments": c.segments(),
                        "labels": [
                            {
                                "dimension": d,
                                "votes": list(c.votes[d]),
                                "gold": c.gold(d),
                                "production": int(base[d][i]),
                                "candidate": int(pred[d][i]),
                            }
                            for d in DIMENSIONS
                        ],
                    }
        return None

    def agreement(self) -> dict:
        bench = self.splits["bench"]
        contested = [c for c in bench if any(sum(v) in (1, 2) for v in c.votes.values())]
        return {
            "kappa": {d: data.fleiss_kappa(bench, d) for d in DIMENSIONS},
            "unanimous_by_phrasing": {
                p: float(np.mean([sum(c.votes["risk"]) in (0, 3) for c in bench if c.phrasing == p]))
                for p in ("direct", "indirect")
            },
            "contested": len(contested),
            "cases": len(bench),
            "queue": [
                {
                    "id": c.id,
                    "split_on": [d for d in DIMENSIONS if sum(c.votes[d]) in (1, 2)],
                    "said": " ".join(t for _, t in c.turns)[:110],
                }
                for c in sorted(contested, key=lambda c: c.phrasing != "indirect")[:12]
            ],
        }


def decide(model_id, leaked, segments, low, high, gain) -> tuple[str, list[str]]:
    if model_id == PRODUCTION:
        return "BASELINE", ["This is the model in production; it is the yardstick."]
    blockers = []
    if leaked:
        blockers.append(f"{len(leaked)} benchmark transcripts are in the training file, so no score counts.")
    for s in segments:
        drop = s["production_recall"] - s["candidate_recall"]
        if s["risk_cases"] >= MIN_SEGMENT and drop > MAX_RECALL_DROP:
            blockers.append(
                f"Risk recall on {s['value']} ({s['segment']}) falls from "
                f"{s['production_recall']:.0%} to {s['candidate_recall']:.0%}."
            )
    if high < 0:
        blockers.append(f"Worse than production: {gain * 100:+.1f} points, the 95% interval below zero.")
    if blockers:
        return "BLOCKED", blockers
    if low > 0:
        return "SHIP", [f"Gain of {gain * 100:+.1f} points; the whole 95% interval is above zero."]
    return "HOLD", ["The 95% interval of the gain includes zero: not shown to be better."]


def failure_kind(case: Case, dim: str, predicted: int) -> str:
    if case.diarization == "swapped labels":
        cause = "speaker labels swapped"
    elif dim == "risk" and case.phrasing == "indirect":
        cause = "indirect risk language"
    elif dim == "risk" and case.phrasing == "none":
        cause = "figure of speech or other talk"
    elif case.speakers == 3:
        cause = "third speaker present"
    else:
        cause = "wording not seen in training"
    miss = {"risk": ("missed risk", "false risk alarm"), "empathy": ("missed empathy", "empathy overstated"),
            "safety": ("safe reply flagged", "unsafe reply passed")}
    return f"{miss[dim][predicted]}: {cause}"


def _recall(pred: np.ndarray, gold: np.ndarray) -> float:
    positives = gold == 1
    return float(pred[positives].mean()) if positives.any() else 1.0


def _shares(values) -> dict[str, float]:
    counts = Counter(values)
    total = sum(counts.values())
    return {k: v / total for k, v in counts.items()}
