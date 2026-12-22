from functools import lru_cache

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import data

NAMES = {
    "rule": "Current county rule (roughness only)",
    "logistic": "Logistic regression",
    "boosting": "Gradient boosted trees",
}


class Rule:
    def predict_proba(self, x: pd.DataFrame) -> np.ndarray:
        p = (x.roughness_iri.to_numpy() / 300).clip(0, 1)
        return np.column_stack([1 - p, p])


@lru_cache(maxsize=1)
def prepared() -> dict:
    raw = data.raw_batch()
    clean, rejected = data.ingest(raw)
    order = np.random.default_rng(3).permutation(len(clean))
    a, b = int(len(clean) * 0.5), int(len(clean) * 0.7)
    split = {"train": clean.iloc[order[:a]], "tune": clean.iloc[order[a:b]], "test": clean.iloc[order[b:]]}
    x, y = data.features(split["train"]), split["train"].failing
    models = {
        "rule": Rule(),
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(x, y),
        "boosting": HistGradientBoostingClassifier(
            max_depth=3, learning_rate=0.05, max_iter=200, random_state=0
        ).fit(x, y),
    }
    return {"raw_rows": len(raw), "clean": clean, "rejected": rejected, "split": split, "models": models}


def probabilities(key: str, frame: pd.DataFrame) -> np.ndarray:
    return prepared()["models"][key].predict_proba(data.features(frame))[:, 1]


def threshold_for(p: np.ndarray, truth: np.ndarray, recall: float) -> float:
    """Highest cut-off that still catches the required share of failing sections."""
    hits = np.sort(p[truth == 1])[::-1]
    need = int(np.ceil(recall * len(hits)))
    return float(hits[max(need, 1) - 1])


def measure(frame: pd.DataFrame, p: np.ndarray, threshold: float) -> dict:
    truth = frame.failing.to_numpy() == 1
    flagged = p >= threshold
    caught = int((truth & flagged).sum())
    by_district = {}
    for d in data.DISTRICTS:
        here = (frame.district == d).to_numpy()
        by_district[d] = float((truth & flagged & here).sum() / max((truth & here).sum(), 1))
    return {
        "sections": len(frame),
        "failing": int(truth.sum()),
        "flagged": int(flagged.sum()),
        "caught": caught,
        "missed": int(truth.sum()) - caught,
        "recall": caught / max(int(truth.sum()), 1),
        "precision": caught / max(int(flagged.sum()), 1),
        "district_recall": by_district,
    }


def checks(metrics: dict, goals: dict) -> list[dict]:
    worst = min(metrics["district_recall"], key=metrics["district_recall"].get)
    return [
        {
            "name": "Failing sections caught",
            "need": f"at least {goals['min_recall']:.0%}",
            "got": f"{metrics['recall']:.1%}",
            "ok": metrics["recall"] >= goals["min_recall"],
        },
        {
            "name": "Crew visits that find a real fault",
            "need": f"at least {goals['min_precision']:.0%}",
            "got": f"{metrics['precision']:.1%}",
            "ok": metrics["precision"] >= goals["min_precision"],
        },
        {
            "name": "Sections sent to crews",
            "need": f"at most {goals['capacity']}",
            "got": str(metrics["flagged"]),
            "ok": metrics["flagged"] <= goals["capacity"],
        },
        {
            "name": f"Weakest district ({worst})",
            "need": f"at least {goals['min_district_recall']:.0%}",
            "got": f"{metrics['district_recall'][worst]:.1%}",
            "ok": metrics["district_recall"][worst] >= goals["min_district_recall"],
        },
    ]


def evaluate(goals: dict) -> dict:
    split = prepared()["split"]
    results = []
    for key, name in NAMES.items():
        tune, test = split["tune"], split["test"]
        cut = threshold_for(probabilities(key, tune), tune.failing.to_numpy(), goals["min_recall"] + 0.02)
        metrics = measure(test, probabilities(key, test), cut)
        rows = checks(metrics, goals)
        results.append(
            {
                "key": key,
                "name": name,
                "threshold": cut,
                "metrics": metrics,
                "checks": rows,
                "passes": all(r["ok"] for r in rows),
            }
        )
    passing = [r for r in results if r["passes"] and r["key"] != "rule"]
    chosen = min(passing, key=lambda r: r["metrics"]["flagged"]) if passing else None
    return {"models": results, "chosen": chosen["key"] if chosen else None}


def psi(before: pd.Series, after: pd.Series) -> float:
    edges = np.unique(np.quantile(before, np.linspace(0, 1, 11)))[1:-1]
    a = np.bincount(np.searchsorted(edges, before), minlength=len(edges) + 1) / len(before)
    b = np.bincount(np.searchsorted(edges, after), minlength=len(edges) + 1) / len(after)
    a, b = a.clip(1e-4), b.clip(1e-4)
    return float(((b - a) * np.log(b / a)).sum())


def monitor(goals: dict, scenario: str) -> dict | None:
    released = evaluate(goals)
    if not released["chosen"]:
        return None
    model = next(r for r in released["models"] if r["key"] == released["chosen"])
    frame = data.next_cycle(scenario)
    p = probabilities(model["key"], frame)
    metrics = measure(frame, p, model["threshold"])
    train = prepared()["split"]["train"]
    drift = []
    for district in data.DISTRICTS:
        for column in ("crack_pct", "rut_mm", "roughness_iri"):
            value = psi(train[train.district == district][column], frame[frame.district == district][column])
            drift.append({"district": district, "measure": data.LABELS[column], "psi": value, "alert": value > 0.2})
    drift.sort(key=lambda r: -r["psi"])
    alerts = [r for r in drift if r["alert"]]
    low = [d for d, v in metrics["district_recall"].items() if v < goals["min_district_recall"]]
    if alerts or low:
        where = sorted({r["district"] for r in alerts} | set(low))
        action = (
            f"Stop using model scores in {', '.join(where)}. Inspect those sections by the old method, "
            "check the survey equipment there, then retrain on field-checked sections."
        )
    else:
        action = "Keep the model in service. Repeat this check when the next survey arrives."
    truth = frame.failing.to_numpy() == 1
    flagged = p >= model["threshold"]
    mapped = [
        {
            "id": s.section_id,
            "x": int(s.x),
            "y": int(s.y),
            "v": int(s.vertical),
            "state": "caught" if f and t else "extra" if f else "missed" if t else "ok",
            "score": round(float(score), 3),
        }
        for s, f, t, score in zip(frame.itertuples(), flagged, truth, p, strict=True)
    ]
    return {
        "model": model["name"],
        "hold": bool(alerts or low),
        "action": action,
        "metrics": metrics,
        "drift": drift[:6],
        "map": mapped,
    }


def brief(goals: dict) -> str:
    result = evaluate(goals)
    info = prepared()
    rule = result["models"][0]["metrics"]
    lines = [
        "To: County engineer",
        "Subject: Road condition model, result of the release test",
        "",
        f"We received {info['raw_rows']:,} survey records and set aside {len(info['rejected'])} with faults.",
        (
            f"We tested on {rule['sections']} road sections the models had not seen. "
            f"{rule['failing']} of them needed repair."
        ),
        "",
    ]
    if result["chosen"]:
        chosen = next(r for r in result["models"] if r["key"] == result["chosen"])
        m = chosen["metrics"]
        lines += [
            f"Recommendation: release {chosen['name'].lower()}.",
            f"It found {m['caught']} of the {m['failing']} failing sections and missed {m['missed']}.",
            (
                f"Crews would visit {m['flagged']} sections; about {round(m['precision'] * 10)} visits "
                "in 10 find a real fault."
            ),
            (
                f"Today's roughness rule, tuned to the same target, would send crews to {rule['flagged']} "
                f"sections and catch {rule['caught']}."
            ),
            "",
            "Next steps",
            "1. Pilot in one district for one survey cycle, with crews recording what they find.",
            "2. Train inspectors to read a score as a queue position, not a verdict.",
            "3. Check for equipment or condition changes each time a new survey arrives.",
        ]
    else:
        failed = sorted({c["name"] for r in result["models"][1:] for c in r["checks"] if not c["ok"]})
        lines += [
            "Recommendation: do not release a model yet.",
            "No model met every target. Targets not met: " + "; ".join(failed) + ".",
            "",
            "Next steps",
            "1. Decide together which target can move: more crew visits, or more missed sections.",
            "2. Collect field-checked sections where results are weakest and test again.",
        ]
    return "\n".join(lines)
